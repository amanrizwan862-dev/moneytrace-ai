import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.run_timing import timestamp_ms
from app.api.routes.analysis import latest
from app.api.routes.auth import current_user, database, require_same_origin
from app.api.routes.datasets import owned_dataset
from app.database.models import AuditLog, GeneratedReport, User


router = APIRouter(prefix="/reports", tags=["reports"])


class ReportRequest(BaseModel):
    dataset_id: str = Field(min_length=32, max_length=32)
    kind: Literal["transactions", "accounts", "network", "investigation", "quality", "evaluation"]
    format: Literal["pdf", "csv"]
    case_id: str | None = Field(default=None, max_length=32)


def report_info(row):
    return {
        "id": row.id, "dataset_id": row.dataset_id, "kind": row.kind, "format": row.format,
        "title": row.title, "created_at_ms": row.created_at_ms,
    }


@router.get("")
def list_reports(dataset_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    owned_dataset(dataset_id, user.id, session)
    rows = session.scalars(select(GeneratedReport).where(GeneratedReport.dataset_id == dataset_id)
        .order_by(GeneratedReport.created_at_ms.desc(), GeneratedReport.id).limit(100))
    return [report_info(row) for row in rows]


def render_report(session: Session, dataset, payload: ReportRequest, *, case=None):
    from app.services.reports import build_report_data, render_csv, render_pdf

    if dataset.status != "ready":
        raise HTTPException(409, "Import the dataset before generating reports.")
    run = latest(session, dataset.id, "completed")
    limit = 10_000 if payload.format == "csv" else 200
    try:
        data = build_report_data(session, dataset, run, payload.kind, payload.case_id, limit, case=case)
    except LookupError as error:
        raise HTTPException(422, str(error)) from error
    return data.title, (render_csv if payload.format == "csv" else render_pdf)(data)


@router.post("/generate", status_code=201, dependencies=[Depends(require_same_origin)])
def generate(payload: ReportRequest, user: User = Depends(current_user), session: Session = Depends(database)):
    dataset = owned_dataset(payload.dataset_id, user.id, session)
    title, content = render_report(session, dataset, payload)
    row = GeneratedReport(
        id=uuid4().hex, dataset_id=dataset.id, title=title, kind=payload.kind, format=payload.format,
        created_at_ms=timestamp_ms(), content=content,
    )
    session.add(row)
    session.add(AuditLog(user_id=user.id, action="generate_report", dataset_id=dataset.id, timestamp=int(time.time())))
    session.commit()
    return report_info(row)


def report_attachment(content: bytes, format: str, filename: str):
    media = "application/pdf" if format == "pdf" else "text/csv; charset=utf-8"
    return Response(
        content, media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )


@router.get("/{report_id}/download")
def download(report_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    row = session.get(GeneratedReport, report_id)
    if row is None:
        raise HTTPException(404, "Report not found.")
    owned_dataset(row.dataset_id, user.id, session)
    return report_attachment(row.content, row.format, f"moneytrace-{row.kind}-{row.id[:8]}.{row.format}")
