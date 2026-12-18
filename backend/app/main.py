from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.agents import router as agents_router
from app.api.routes.analysis import router as analysis_router
from app.api.routes.auth import router as auth_router
from app.api.routes.datasets import router as datasets_router
from app.api.routes.reports import router as reports_router
from app.api.routes.settings import router as settings_router
from app.api.routes.workspace import router as workspace_router
from app.core.config import Settings
from app.database.connection import make_engine


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = make_engine(config.database_url)
        try:
            yield
        finally:
            app.state.engine.dispose()

    app = FastAPI(title="MoneyTrace AI", version="0.1.0", lifespan=lifespan)
    app.state.settings = config
    app.include_router(auth_router, prefix="/api")
    app.include_router(datasets_router, prefix="/api")
    app.include_router(analysis_router, prefix="/api")
    app.include_router(agents_router, prefix="/api")
    app.include_router(workspace_router, prefix="/api")
    app.include_router(settings_router, prefix="/api")
    app.include_router(reports_router, prefix="/api")

    @app.get("/api/health", tags=["system"])
    def health():
        return {"status": "ok"}

    return app


app = create_app()
