"""Public, read-only access to the isolated synthetic professor demo."""

import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.agents.investigation import answer_question, build_report
from app.analysis.contracts import DetectionConfig
from app.analysis.run_timing import timestamp_ms
from app.api.routes.agents import (
    CaseQuestion, CaseSubject, case_info, prepare_case, resolve_case, router as agents_router,
)
from app.api.routes.analysis import latest, router as analysis_router
from app.api.routes.auth import current_user, database
from app.api.routes.datasets import DEMO_KEY, router as datasets_router
from app.api.routes.reports import ReportRequest, render_report, report_attachment, router as reports_router
from app.api.routes.workspace import router as workspace_router
from app.core.config import PROJECT_ROOT, Settings
from app.database.models import Dataset, InvestigationCase, User


SNAPSHOT = PROJECT_ROOT / "deploy" / "public-demo.sqlite3"
GUEST_EMAIL = "public-reviewer@moneytrace-demo.org"
RUN_PATH = "/api/public-demo/run"
REPORT_PATH = "/api/public-demo/reports"
CASE_PATH = "/api/public-demo/cases"
QUESTION_PATH = "/api/public-demo/cases/question"


class DemoCaseRequest(CaseSubject):
    dataset_id: str = Field(min_length=32, max_length=32)


class DemoQuestion(CaseQuestion):
    dataset_id: str = Field(min_length=32, max_length=32)
    case_id: str | None = Field(default=None, min_length=32, max_length=32)
    case_subject: CaseSubject | None = None

    @model_validator(mode="after")
    def validate_case(self):
        if (self.case_id is None) == (self.case_subject is None):
            raise ValueError("Choose one case to ask about.")
        return self


class DemoReportRequest(ReportRequest):
    case_subject: CaseSubject | None = None


def create_public_demo(snapshot: Path = SNAPSHOT) -> FastAPI:
    # The SQLite connection enforces read-only access independently of HTTP routing.
    uri = snapshot.resolve().as_uri() + "?mode=ro&immutable=1"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = create_engine("sqlite://", poolclass=NullPool, creator=lambda: sqlite3.connect(
            uri, uri=True, check_same_thread=False,
        ))
        try:
            yield
        finally:
            app.state.engine.dispose()

    app = FastAPI(title="MoneyTrace AI Public Demo", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = Settings(_env_file=None, gemini_api_key=None, gemini_model="", gemini_allow_external=False)

    def guest(session: Session = Depends(database)) -> User:
        user = session.scalar(select(User).where(User.email == GUEST_EMAIL, User.role == "demo"))
        if user is None:
            raise HTTPException(503, "The synthetic demo is unavailable.")
        return user

    app.dependency_overrides[current_user] = guest

    @app.middleware("http")
    async def readonly(request: Request, call_next):
        is_demo_action = request.method == "POST" and request.url.path in {RUN_PATH, REPORT_PATH, CASE_PATH, QUESTION_PATH}
        if request.method not in {"GET", "HEAD"} and not is_demo_action:
            return JSONResponse({"detail": "The public demo is read-only."}, status_code=405,
                                headers={"Allow": "GET, HEAD"})
        return await call_next(request)

    @app.get("/api/auth/me")
    def me(user: User = Depends(current_user)):
        return {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "public_demo": True}

    @app.get("/api/health")
    def health():
        return {"status": "ok", "mode": "public-demo"}

    def sample_dataset(session: Session, user: User) -> Dataset:
        dataset = session.scalar(select(Dataset).where(
            Dataset.owner_id == user.id, Dataset.demo_key == DEMO_KEY, Dataset.status == "ready",
        ))
        if dataset is None:
            raise HTTPException(503, "The synthetic demo is unavailable.")
        return dataset

    def requested_sample(session: Session, user: User, dataset_id: str) -> Dataset:
        dataset = sample_dataset(session, user)
        if dataset_id != dataset.id:
            raise HTTPException(404, "Dataset not found.")
        return dataset

    def draft_case(session: Session, dataset_id: str, subject: CaseSubject) -> InvestigationCase:
        run_id, title, findings = prepare_case(session, dataset_id, subject)
        return InvestigationCase(
            id=uuid4().hex, dataset_id=dataset_id, run_id=run_id, title=title, status="open",
            target_type=subject.target_type, target=subject.target, created_at_ms=timestamp_ms(),
            findings=findings, report=build_report(findings, False, app.state.settings),
        )

    @app.post(CASE_PATH, status_code=201)
    def open_demo_case(
        payload: DemoCaseRequest, user: User = Depends(current_user), session: Session = Depends(database),
    ):
        dataset = requested_sample(session, user, payload.dataset_id)
        return case_info(draft_case(session, dataset.id, payload), full=True)

    @app.post(QUESTION_PATH)
    def ask_demo_case(
        payload: DemoQuestion, user: User = Depends(current_user), session: Session = Depends(database),
    ):
        dataset = requested_sample(session, user, payload.dataset_id)
        if payload.case_subject is not None:
            _, _, findings = prepare_case(session, dataset.id, payload.case_subject)
        else:
            findings = resolve_case(session, dataset.id, payload.case_id).findings
        return answer_question(findings, payload.question.strip())

    @app.post(REPORT_PATH)
    def generate_demo_report(
        payload: DemoReportRequest, user: User = Depends(current_user), session: Session = Depends(database),
    ):
        dataset = requested_sample(session, user, payload.dataset_id)
        case = None
        if payload.kind == "investigation" and payload.case_subject is not None:
            case = draft_case(session, dataset.id, payload.case_subject)
        _, content = render_report(session, dataset, payload, case=case)
        return report_attachment(content, payload.format, f"moneytrace-{payload.kind}-demo.{payload.format}")

    @app.post(RUN_PATH)
    def run_demo(user: User = Depends(current_user), session: Session = Depends(database)):
        from app.agents.pipeline import (
            AnomalyDetectionAgent, DataProcessingAgent, GraphAnalysisAgent, InvestigationAgent,
            PatternDetectionAgent, RiskAssessmentAgent,
        )

        dataset = sample_dataset(session, user)
        saved = latest(session, dataset.id, "completed")
        if saved is None:
            raise HTTPException(503, "The synthetic demo is unavailable.")

        config = DetectionConfig.model_validate(saved.config)
        data = DataProcessingAgent().run(session, dataset.id)
        anomaly = AnomalyDetectionAgent().run(data, config)
        graph = GraphAnalysisAgent().run(data, config)
        patterns = PatternDetectionAgent().run(data, config)
        risk = RiskAssessmentAgent().run(data, anomaly, graph, patterns, config)
        return {**risk.summary, "investigation_summary": InvestigationAgent().run(risk)}

    for router in (datasets_router, analysis_router, agents_router, reports_router, workspace_router):
        app.include_router(router, prefix="/api")
    return app


app = create_public_demo()
