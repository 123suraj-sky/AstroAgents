"""AstroAgents FastAPI application and durable investigation worker lifecycle."""

import asyncio
from contextlib import asynccontextmanager
from threading import Event

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import websocket
from app.api.routes import investigations, targets
from app.config.settings import Settings
from app.database.session import InvestigationStore
from app.schemas.research import Failure
from app.services.research_service import run_worker
from app.services.targets import TargetIndex


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_environment()
    store = InvestigationStore(settings.database_url) if settings.database_url else None

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if store is None:
            yield
            return
        await asyncio.to_thread(store.initialize)
        stopped = Event()
        worker = asyncio.create_task(
            asyncio.to_thread(run_worker, store, settings, stopped)
        )
        try:
            yield
        finally:
            stopped.set()
            await worker

    application = FastAPI(title="AstroAgents API", version="0.1.0", lifespan=lifespan)
    application.state.store = store
    application.state.settings = settings
    application.state.targets = TargetIndex(settings)
    application.include_router(targets.router)
    application.include_router(investigations.router)
    application.include_router(websocket.router)

    @application.exception_handler(investigations.ApiFailure)
    async def api_failure(
        request: Request, error: investigations.ApiFailure
    ) -> JSONResponse:
        return JSONResponse(
            error.failure.model_dump(mode="json"), status_code=error.http_status
        )

    @application.exception_handler(RequestValidationError)
    async def invalid_request(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        issues = [
            ".".join(map(str, issue["loc"])) + " " + issue["msg"]
            for issue in error.errors()
        ]
        failure = Failure(
            stage="request",
            code="invalid_request",
            message="; ".join(issues),
            retryable=False,
        )
        return JSONResponse(failure.model_dump(mode="json"), status_code=422)

    @application.exception_handler(psycopg.Error)
    async def database_error(request: Request, error: psycopg.Error) -> JSONResponse:
        failure = Failure(
            stage="request",
            code="data_unavailable",
            retryable=True,
            message="Investigation storage is unavailable. Retry after it reconnects.",
        )
        return JSONResponse(failure.model_dump(mode="json"), status_code=503)

    @application.get("/")
    def read_root() -> dict[str, str]:
        return {"name": "AstroAgents API", "status": "ok"}

    @application.get("/health")
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
