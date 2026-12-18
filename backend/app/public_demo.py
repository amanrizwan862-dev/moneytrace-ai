"""Public, read-only access to the isolated synthetic professor demo."""

import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.analysis.contracts import DetectionConfig
from app.api.routes.agents import router as agents_router
from app.api.routes.analysis import latest, router as analysis_router
from app.api.routes.auth import current_user, database
from app.api.routes.datasets import DEMO_KEY, router as datasets_router
from app.api.routes.reports import ReportRequest, render_report, report_attachment, router as reports_router
from app.api.routes.workspace import router as workspace_router
from app.core.config import PROJECT_ROOT, Settings
from app.database.models import Dataset, User


SNAPSHOT = PROJECT_ROOT / "deploy" / "public-demo.sqlite3"
GUEST_EMAIL = "public-reviewer@moneytrace-demo.org"
RUN_PATH = "/api/public-demo/run"
REPORT_PATH = "/api/public-demo/reports"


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
        is_demo_action = request.method == "POST" and request.url.path in {RUN_PATH, REPORT_PATH}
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

    @app.post(REPORT_PATH)
    def generate_demo_report(
        payload: ReportRequest, user: User = Depends(current_user), session: Session = Depends(database),
    ):
        dataset = sample_dataset(session, user)
        if payload.dataset_id != dataset.id:
            raise HTTPException(404, "Dataset not found.")
        _, content = render_report(session, dataset, payload)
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
