import time
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer
from starlette.concurrency import run_in_threadpool

from app.api.routes.auth import current_user, database, require_same_origin
from app.core.config import PROJECT_ROOT
from app.database.models import AuditLog, Dataset, DatasetPreference, Transaction, User
from app.services.dataset_import import (
    MAX_UPLOAD_BYTES,
    OPTIONAL_FIELDS,
    REQUIRED_FIELDS,
    DatasetInputError,
    MappingOptions,
    file_info,
    parse_file,
    review_rows,
    suggest_mapping,
)


router = APIRouter(prefix="/datasets", tags=["datasets"])
writes = [Depends(require_same_origin)]


def metadata(dataset):
    return {
        "id": dataset.id, "filename": dataset.filename, "status": dataset.status,
        "uploaded_at": dataset.uploaded_at, "record_count": dataset.record_count,
        "processing_summary": dataset.processing_summary, "is_demo": dataset.demo_key is not None,
    }


def owned_dataset(dataset_id, owner, session):
    dataset = session.scalar(
        select(Dataset).where(Dataset.id == dataset_id, Dataset.owner_id == owner)
        .options(defer(Dataset.staged_rows), defer(Dataset.row_issues))
    )
    if dataset is None:
        raise HTTPException(404, "Dataset not found.")
    return dataset


def draft_rows(dataset):
    if dataset.staged_rows is None:
        raise HTTPException(409, "This draft changed. Reload the dataset before retrying.")
    return dataset.staged_rows


def audit(session, user_id, action, dataset_id):
    session.add(AuditLog(user_id=user_id, action=action, dataset_id=dataset_id, timestamp=int(time.time())))


def send_quality(summary, issues, offset, limit):
    return {**summary, "issues": issues[offset:offset + limit], "issue_offset": offset}


@router.get("")
def list_datasets(user: User = Depends(current_user), session: Session = Depends(database)):
    datasets = session.scalars(
        select(Dataset).where(Dataset.owner_id == user.id)
        .options(defer(Dataset.staged_rows), defer(Dataset.row_issues))
        .order_by(Dataset.uploaded_at.desc(), Dataset.id)
    )
    preference = session.get(DatasetPreference, user.id)
    return {
        "items": [metadata(dataset) for dataset in datasets],
        "selected_id": preference.dataset_id if preference else None,
    }


@router.post("/upload", status_code=201, dependencies=writes)
async def upload_dataset(
    request: Request, filename: str = Query(min_length=1, max_length=255),
    user: User = Depends(current_user), session: Session = Depends(database),
):
    try:
        name, extension = file_info(filename)
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > MAX_UPLOAD_BYTES:
                raise HTTPException(413, "File exceeds the 8 MiB upload limit.")
            data.extend(chunk)
        if not data:
            raise HTTPException(422, "The file is empty.")
        columns, rows = await run_in_threadpool(parse_file, bytes(data), extension)
    except DatasetInputError as exc:
        raise HTTPException(422, str(exc)) from exc

    dataset = Dataset(
        id=uuid4().hex, owner_id=user.id, filename=name, uploaded_at=int(time.time()),
        status="draft", record_count=len(rows), columns=columns, staged_rows=rows,
    )
    session.add(dataset)
    audit(session, user.id, "upload_dataset", dataset.id)
    session.commit()
    return metadata(dataset)


DEMO_KEY = "synthetic-detection-v1"


def set_selected(session, user_id, dataset_id):
    preference = session.get(DatasetPreference, user_id)
    if preference is None:
        session.add(DatasetPreference(user_id=user_id, dataset_id=dataset_id))
    else:
        preference.dataset_id = dataset_id


@router.post("/demo", dependencies=writes)
def load_demo(user: User = Depends(current_user), session: Session = Depends(database)):
    owner = user.id
    existing = select(Dataset).where(Dataset.owner_id == owner, Dataset.demo_key == DEMO_KEY)
    dataset = session.scalar(existing)
    try:
        if dataset is None:
            sample = PROJECT_ROOT / "demo" / "synthetic-detection-sample.csv"
            try:
                columns, rows = parse_file(sample.read_bytes(), ".csv")
                options = MappingOptions(mapping=suggest_mapping(columns))
                dataset_id = uuid4().hex
                records, issues, summary = review_rows(dataset_id, columns, rows, options)
            except (OSError, DatasetInputError) as error:
                raise HTTPException(503, "The bundled synthetic demo is unavailable.") from error
            if not records or issues:
                raise HTTPException(503, "The bundled synthetic demo did not pass validation.")
            dataset = Dataset(
                id=dataset_id, owner_id=owner, filename=sample.name,
                uploaded_at=int(time.time()), status="ready", record_count=len(records),
                demo_key=DEMO_KEY, columns=columns, processing_summary=summary, row_issues=[],
                import_options=options.model_dump(),
            )
            session.add(dataset)
            session.flush()
            session.execute(insert(Transaction), records)
            audit(session, owner, "load_synthetic_demo", dataset.id)
        set_selected(session, owner, dataset.id)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        dataset = session.scalar(existing)
        if dataset is None:
            raise HTTPException(409, "Dataset selection changed. Try loading the demo again.") from error
        set_selected(session, owner, dataset.id)
        session.commit()
    return metadata(dataset)


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    return metadata(owned_dataset(dataset_id, user.id, session))


@router.get("/{dataset_id}/preview")
def preview(
    dataset_id: str, offset: int = Query(0, ge=0, le=50_000), limit: int = Query(10, ge=1, le=100),
    user: User = Depends(current_user), session: Session = Depends(database),
):
    dataset = owned_dataset(dataset_id, user.id, session)
    if dataset.status == "draft":
        return {
            **metadata(dataset), "columns": dataset.columns, "rows": draft_rows(dataset)[offset:offset + limit],
            "mapping": suggest_mapping(dataset.columns), "required_fields": REQUIRED_FIELDS,
            "optional_fields": OPTIONAL_FIELDS,
        }

    columns = ("source_row", "transaction_id", *REQUIRED_FIELDS, "currency", "transaction_type", "label")
    columns += tuple(field for field in ("sender_country", "receiver_country") if field in dataset.import_options["mapping"])
    records = session.scalars(
        select(Transaction).where(Transaction.dataset_id == dataset.id)
        .order_by(Transaction.source_row).offset(offset).limit(limit)
    )
    return {
        **metadata(dataset), "columns": columns,
        "rows": [[getattr(record, column) for column in columns] for record in records],
        "mapping": dataset.import_options["mapping"], "required_fields": REQUIRED_FIELDS,
        "optional_fields": OPTIONAL_FIELDS,
    }


@router.post("/{dataset_id}/quality", dependencies=writes)
def quality(
    dataset_id: str, options: MappingOptions, offset: int = Query(0, ge=0, le=50_000),
    user: User = Depends(current_user), session: Session = Depends(database),
):
    dataset = owned_dataset(dataset_id, user.id, session)
    if dataset.status == "ready":
        return send_quality(dataset.processing_summary, dataset.row_issues, offset, 10)
    try:
        _, issues, summary = review_rows(dataset.id, dataset.columns, draft_rows(dataset), options)
    except DatasetInputError as exc:
        raise HTTPException(422, str(exc)) from exc
    return send_quality(summary, issues, offset, 10)


@router.get("/{dataset_id}/quality")
def saved_quality(
    dataset_id: str, offset: int = Query(0, ge=0, le=50_000),
    user: User = Depends(current_user), session: Session = Depends(database),
):
    dataset = owned_dataset(dataset_id, user.id, session)
    if dataset.status != "ready":
        raise HTTPException(409, "Review the mapped draft first.")
    return send_quality(dataset.processing_summary, dataset.row_issues, offset, 10)


@router.post("/{dataset_id}/import", dependencies=writes)
def import_dataset(
    dataset_id: str, options: MappingOptions,
    user: User = Depends(current_user), session: Session = Depends(database),
):
    dataset = owned_dataset(dataset_id, user.id, session)
    if dataset.status == "ready":
        if dataset.import_options == options.model_dump():
            return metadata(dataset)
        raise HTTPException(409, "This dataset has already been imported.")
    try:
        records, issues, summary = review_rows(dataset.id, dataset.columns, draft_rows(dataset), options)
    except DatasetInputError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not records:
        raise HTTPException(422, "There are no valid records to import.")
    if issues and not options.exclude_invalid:
        raise HTTPException(422, "Review the flagged rows and confirm their exclusion before importing.")

    claimed = session.execute(
        update(Dataset).where(Dataset.id == dataset.id, Dataset.status == "draft")
        .values(
            status="ready", record_count=len(records), processing_summary=summary,
            row_issues=issues, import_options=options.model_dump(), staged_rows=None,
        )
    )
    if claimed.rowcount != 1:
        raise HTTPException(409, "The dataset changed during import. Reload it before retrying.")
    for offset in range(0, len(records), 1000):
        session.execute(insert(Transaction), records[offset:offset + 1000])
    audit(session, user.id, "import_dataset", dataset.id)
    session.commit()
    return metadata(dataset)


@router.post("/{dataset_id}/select", status_code=204, dependencies=writes)
def select_dataset(dataset_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    dataset = owned_dataset(dataset_id, user.id, session)
    if dataset.status != "ready":
        raise HTTPException(409, "Import this dataset before selecting it.")
    set_selected(session, user.id, dataset.id)
    audit(session, user.id, "select_dataset", dataset.id)
    session.commit()
    return Response(status_code=204)


@router.delete("/{dataset_id}", status_code=204, dependencies=writes)
def delete_dataset(dataset_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    dataset = owned_dataset(dataset_id, user.id, session)
    session.delete(dataset)
    audit(session, user.id, "delete_dataset", dataset.id)
    session.commit()
    return Response(status_code=204)
