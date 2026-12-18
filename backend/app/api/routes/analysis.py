import time
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.records import finish_unresolved_stages, queue_stages
from app.analysis.contracts import DetectionConfig, Evidence
from app.analysis.run_timing import STALE_RUN_MS, timestamp_ms
from app.analysis.scoring import ACCOUNT_RISK_POLICY, account_risk_score
from app.api.routes.auth import current_user, database, require_same_origin
from app.api.routes.datasets import owned_dataset
from app.database.models import AccountResult, AnalysisRun, AuditLog, Transaction, TransactionResult, User, UserSettings
from app.services.workspace_data import TransactionFilters, account_currency_totals, account_view, transaction_rows, transfer_view


router = APIRouter(prefix="/analysis", tags=["analysis"])


def run_info(run):
    if run is None:
        return None
    return {
        "id": run.id, "status": run.status, "started_at_ms": run.started_at_ms,
        "finished_at_ms": run.finished_at_ms, "failure": run.failure,
    }


def latest(session, dataset_id, status=None):
    statement = select(AnalysisRun).where(AnalysisRun.dataset_id == dataset_id)
    if status:
        statement = statement.where(AnalysisRun.status == status)
    return session.scalar(statement.order_by(AnalysisRun.started_at_ms.desc(), AnalysisRun.id.desc()).limit(1))


@router.post("/{dataset_id}/run", status_code=202, dependencies=[Depends(require_same_origin)])
def start(
    dataset_id: str, request: Request, tasks: BackgroundTasks, config: DetectionConfig | None = None,
    user: User = Depends(current_user), session: Session = Depends(database),
):
    dataset = owned_dataset(dataset_id, user.id, session)
    if dataset.status != "ready":
        raise HTTPException(409, "Import the dataset before running analysis.")
    now = timestamp_ms()
    expired = session.execute(
        update(AnalysisRun).where(
            AnalysisRun.active_dataset == dataset_id,
            AnalysisRun.started_at_ms < now - STALE_RUN_MS,
        ).values(
            active_dataset=None, status="failed", finished_at_ms=now,
            failure="A previous run timed out or was interrupted.",
        ).returning(AnalysisRun.id)
    ).scalars().all()
    for expired_id in expired:
        finish_unresolved_stages(session, expired_id, now, "Analysis timed out or was interrupted.")
    existing = session.scalar(select(AnalysisRun).where(AnalysisRun.active_dataset == dataset_id))
    if existing is not None:
        return run_info(existing)
    run_id = uuid4().hex
    stored = session.get(UserSettings, user.id) if config is None else None
    selected_config = config or (DetectionConfig.model_validate(stored.detection) if stored else DetectionConfig())
    run = AnalysisRun(
        id=run_id, dataset_id=dataset_id, active_dataset=dataset_id, status="queued",
        config=selected_config.model_dump(), started_at_ms=now,
    )
    session.add(run)
    session.add(AuditLog(user_id=user.id, action="start_analysis", dataset_id=dataset_id, timestamp=int(time.time())))
    try:
        session.flush()
        queue_stages(session, run_id)
        session.commit()
    except IntegrityError:
        session.rollback()
        active = session.scalar(select(AnalysisRun).where(AnalysisRun.active_dataset == dataset_id))
        if active:
            return run_info(active)
        raise HTTPException(409, "The dataset changed before analysis could start.") from None
    from app.analysis.jobs import run_analysis
    tasks.add_task(run_analysis, request.app.state.engine, run_id)
    return run_info(run)


@router.get("/{dataset_id}/status")
def status(dataset_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    owned_dataset(dataset_id, user.id, session)
    run = latest(session, dataset_id)
    current = run_info(run)
    if run and run.active_dataset and run.started_at_ms < timestamp_ms() - STALE_RUN_MS:
        return {
            **current, "status": "failed", "failure": "This run timed out or was interrupted. Start analysis again.",
        }
    return current


@router.get("/{dataset_id}/results")
def results(dataset_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    owned_dataset(dataset_id, user.id, session)
    run = latest(session, dataset_id, "completed")
    if run is None:
        return None
    return {"run": run_info(run), "summary": run.summary, "config": run.config}


@router.get("/{dataset_id}/transactions")
def transactions(
    dataset_id: str, filters: Annotated[TransactionFilters, Query()],
    user: User = Depends(current_user), session: Session = Depends(database),
):
    owned_dataset(dataset_id, user.id, session)
    run = latest(session, dataset_id, "completed")
    if run is None:
        return {"items": [], "total": 0}
    query = transaction_rows(dataset_id, run.id, filters)
    total = session.scalar(select(func.count()).select_from(query.with_only_columns(Transaction.id).subquery()))
    rows = session.execute(query.order_by(*filters.order()).offset(filters.offset).limit(filters.limit))
    return {"total": total, "items": [transfer_view(row, result) for row, result in rows]}


@router.get("/{dataset_id}/transactions/{record_id}")
def transaction_detail(
    dataset_id: str, record_id: int, user: User = Depends(current_user), session: Session = Depends(database),
):
    owned_dataset(dataset_id, user.id, session)
    run = latest(session, dataset_id, "completed")
    if run:
        row = session.execute(
            transaction_rows(dataset_id, run.id, TransactionFilters()).where(Transaction.id == record_id)
        ).one_or_none()
        if row:
            return transfer_view(*row)
    raise HTTPException(404, "Transaction results not found.")


@router.get("/{dataset_id}/account-risk")
def account_risk_detail(
    dataset_id: str, account: str = Query(min_length=1, max_length=255),
    user: User = Depends(current_user), session: Session = Depends(database),
):
    owned_dataset(dataset_id, user.id, session)
    run = latest(session, dataset_id, "completed")
    if run is None:
        raise HTTPException(404, "No saved account results.")
    result = session.scalar(select(AccountResult).where(
        AccountResult.run_id == run.id, AccountResult.account_identifier == account,
    ))
    if result is None:
        raise HTTPException(404, "Account results not found.")
    config = DetectionConfig.model_validate(run.config)
    specific_policy = run.summary.get("account_risk_policy") == ACCOUNT_RISK_POLICY
    filters = TransactionFilters(account=account)
    candidates = session.execute(
        transaction_rows(dataset_id, run.id, filters).where(TransactionResult.risk_score >= result.score)
        .order_by(*filters.order())
    )
    for row, outcome in candidates:
        signals = [Evidence(**item) for item in outcome.evidence] if specific_policy else []
        score = account_risk_score(account, outcome.risk_score, signals, config) if specific_policy else outcome.risk_score
        if score == result.score:
            return {
                "account": account, "score": score, "category": result.category,
                "medium_threshold": config.medium_threshold, "high_threshold": config.high_threshold,
                "specific_evidence_required": specific_policy,
                "capped": score < outcome.risk_score,
                "transfer": transfer_view(row, outcome),
            }
    raise HTTPException(404, "Supporting transaction results not found.")


@router.get("/{dataset_id}/accounts")
def accounts(
    dataset_id: str, offset: int = Query(0, ge=0, le=100_000), limit: int = Query(10, ge=1, le=100),
    query: str = Query("", max_length=255), risk_band: str = Query("", pattern="^(low|medium|high)?$"),
    sort: str = Query("risk", pattern="^(risk|activity|account)$"),
    user: User = Depends(current_user), session: Session = Depends(database),
):
    owned_dataset(dataset_id, user.id, session)
    run = latest(session, dataset_id, "completed")
    if run is None:
        return {"items": [], "total": 0}
    conditions = [AccountResult.run_id == run.id]
    if query.strip():
        conditions.append(AccountResult.account_identifier.icontains(query.strip(), autoescape=True))
    if risk_band:
        conditions.append(AccountResult.category == risk_band)
    ordering = {
        "risk": AccountResult.score.desc(), "activity": AccountResult.transaction_count.desc(),
        "account": AccountResult.account_identifier.asc(),
    }
    rows = session.scalars(
        select(AccountResult).where(*conditions)
        .order_by(ordering[sort], AccountResult.account_identifier).offset(offset).limit(limit)
    ).all()
    totals = account_currency_totals(session, dataset_id, [row.account_identifier for row in rows])
    return {
        "total": session.scalar(select(func.count(AccountResult.id)).where(*conditions)),
        "items": [account_view(row, totals) for row in rows],
    }
