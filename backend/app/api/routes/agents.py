import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from app.agents.investigation import TargetUnavailable, answer_question, build_report, case_findings
from app.agents.records import STAGES
from app.agents.provider import provider_state
from app.analysis.run_timing import STALE_RUN_MS, timestamp_ms
from app.api.routes.analysis import latest, run_info
from app.api.routes.auth import current_user, database, require_same_origin
from app.api.routes.datasets import owned_dataset
from app.database.models import AgentExecution, AuditLog, InvestigationCase, User


router = APIRouter(prefix="/agents", tags=["agents"])
writes = [Depends(require_same_origin)]


class CaseSubject(BaseModel):
    target_type: Literal["transaction", "account"]
    target: str = Field(min_length=1, max_length=255)


class CaseRequest(CaseSubject):
    use_gemini: bool = False


class CaseQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=350)


class CaseStatus(BaseModel):
    status: Literal["open", "reviewed"]


@router.get("/provider")
def get_provider(request: Request, _user: User = Depends(current_user)):
    return provider_state(request.app.state.settings)


@router.get("/{dataset_id}/status")
def status(dataset_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    owned_dataset(dataset_id, user.id, session)
    run = latest(session, dataset_id)
    if run is None:
        return {"run": None, "stages": []}
    expired = run.active_dataset and run.started_at_ms < timestamp_ms() - STALE_RUN_MS
    labels = dict(STAGES)
    stored = session.scalars(
        select(AgentExecution).where(AgentExecution.run_id == run.id).order_by(AgentExecution.position)
    ).all()
    states = {"queued": "skipped", "running": "failed"} if expired else {}
    return {
        "run": run_info(run),
        "stages": [
            {
                "code": row.code, "label": labels[row.code], "status": states.get(row.status, row.status),
                "started_at_ms": row.started_at_ms, "finished_at_ms": row.finished_at_ms,
                "result": row.result, "failure": row.failure,
            }
            for row in stored
        ],
    }


def case_info(record, *, full=False):
    body = {
        "id": record.id, "run_id": record.run_id, "target_type": record.target_type, "title": record.title,
        "status": record.status, "created_at_ms": record.created_at_ms,
    }
    if full:
        body.update(findings=record.findings, report=record.report)
    return body


def resolve_case(session, dataset_id, case_id):
    record = session.scalar(select(InvestigationCase).where(
        InvestigationCase.id == case_id, InvestigationCase.dataset_id == dataset_id,
    ))
    if record is None:
        raise HTTPException(404, "Investigation case not found.")
    return record


def prepare_case(session: Session, dataset_id: str, subject: CaseSubject):
    run = latest(session, dataset_id, "completed")
    if run is None:
        raise HTTPException(409, "Complete a dataset analysis before opening a case.")
    try:
        title, findings = case_findings(session, dataset_id, run.id, subject.target_type, subject.target)
    except TargetUnavailable as error:
        raise HTTPException(404, "The selected subject was not found in this analysis.") from error
    return run.id, title, findings


@router.post("/{dataset_id}/investigate", status_code=201, dependencies=writes)
def investigate(
    dataset_id: str, payload: CaseRequest, request: Request,
    user: User = Depends(current_user), session: Session = Depends(database),
):
    owned_dataset(dataset_id, user.id, session)
    run_id, title, findings = prepare_case(session, dataset_id, payload)
    user_id = user.id
    session.rollback()
    report = build_report(findings, payload.use_gemini, request.app.state.settings)
    record = InvestigationCase(
        id=uuid4().hex, run_id=run_id, dataset_id=dataset_id, target_type=payload.target_type,
        target=payload.target, title=title, status="open", created_at_ms=timestamp_ms(), findings=findings, report=report,
    )
    owned_dataset(dataset_id, user_id, session)
    session.add(record)
    session.add(AuditLog(user_id=user_id, action="open_investigation", dataset_id=dataset_id, timestamp=int(time.time())))
    session.commit()
    return case_info(record, full=True)


@router.get("/{dataset_id}/cases")
def list_cases(dataset_id: str, user: User = Depends(current_user), session: Session = Depends(database)):
    owned_dataset(dataset_id, user.id, session)
    rows = session.scalars(
        select(InvestigationCase).where(InvestigationCase.dataset_id == dataset_id)
        .options(defer(InvestigationCase.findings), defer(InvestigationCase.report))
        .order_by(InvestigationCase.created_at_ms.desc(), InvestigationCase.id).limit(100)
    )
    return [case_info(row) for row in rows]


@router.get("/{dataset_id}/cases/{case_id}")
def get_case(
    dataset_id: str, case_id: str, user: User = Depends(current_user), session: Session = Depends(database),
):
    owned_dataset(dataset_id, user.id, session)
    return case_info(resolve_case(session, dataset_id, case_id), full=True)


@router.patch("/{dataset_id}/cases/{case_id}", dependencies=writes)
def update_case(
    dataset_id: str, case_id: str, payload: CaseStatus,
    user: User = Depends(current_user), session: Session = Depends(database),
):
    owned_dataset(dataset_id, user.id, session)
    record = resolve_case(session, dataset_id, case_id)
    record.status = payload.status
    session.add(AuditLog(user_id=user.id, action="update_investigation_status", dataset_id=dataset_id, timestamp=int(time.time())))
    session.commit()
    return case_info(record, full=True)


@router.post("/{dataset_id}/cases/{case_id}/question", dependencies=writes)
def question(
    dataset_id: str, case_id: str, payload: CaseQuestion,
    user: User = Depends(current_user), session: Session = Depends(database),
):
    owned_dataset(dataset_id, user.id, session)
    record = resolve_case(session, dataset_id, case_id)
    return answer_question(record.findings, payload.question.strip())
