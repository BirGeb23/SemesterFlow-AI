import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import anyio
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.academic import router as academic_router
from app.api.v1.agent import router as agent_router
from app.api.v1.availability import router as availability_router
from app.api.v1.identity import router as identity_router
from app.api.v1.intelligence import router as intelligence_router
from app.api.v1.proposals import router as proposal_router
from app.api.v1.recovery import router as recovery_router
from app.api.v1.risks import router as risk_router
from app.api.v1.router import router
from app.api.v1.schedule import router as schedule_router
from app.api.v1.steps import router as step_router
from app.core.config import Settings
from app.db.connection import connect
from app.integrations.firebase import Emulator, Rejected, Unavailable
from app.services.intake import ROUTE
from app.services.sessions import LoginLimit, maintain


def cleanup(app: FastAPI) -> None:
    try:
        with Session(app.state.engine) as db:
            from app.repositories.schedule import cleanup as clean_drafts

            maintain(db, app.state.provider, datetime.now(UTC))
            clean_drafts(db, datetime.now(UTC))
            from app.repositories.intelligence import purge

            purge(db, datetime.now(UTC))
            db.commit()
    except SQLAlchemyError:
        logging.warning("Local database unavailable during identity cleanup")


async def hourly(app: FastAPI) -> None:
    while True:
        await anyio.to_thread.run_sync(cleanup, app)
        await anyio.sleep(60)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    if not hasattr(app.state, "engine"):
        yield
        return
    try:
        async with anyio.create_task_group() as group:
            group.start_soon(hourly, app)
            yield
            group.cancel_scope.cancel()
    finally:
        app.state.engine.dispose()
        app.state.provider.close()


def create_app() -> FastAPI:
    settings = Settings()
    app = FastAPI(title="SemesterFlow AI", version="0.2.0", lifespan=lifespan)
    app.state.origins = [str(url).rstrip("/") for url in settings.cors_allowed_origins]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app.state.origins,
        allow_methods=["GET"],
    )
    app.include_router(router)
    if settings.auth_mode == "emulator":
        app.state.engine = connect(settings)
        app.state.provider = Emulator()
        app.state.limit = LoginLimit()
        app.include_router(identity_router, prefix="/api/v1")
        app.include_router(academic_router)
        app.include_router(agent_router)
        app.include_router(step_router)
        app.include_router(availability_router)
        app.include_router(schedule_router)
        app.include_router(risk_router)
        app.include_router(recovery_router)
        app.include_router(proposal_router)
        app.include_router(intelligence_router)

    @app.middleware("http")
    async def privacy(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            size = request.headers.get("content-length", "")
            upload = request.method == "PUT" and ROUTE.fullmatch(request.url.path)
            if (
                not size.isascii()
                or not size.isdecimal()
                or len(size) > 5
                or len(request.headers.getlist("content-length")) != 1
                or int(size) > (65536 if upload else 8192)
                or "content-encoding" in request.headers
                or "transfer-encoding" in request.headers
            ):
                return JSONResponse(
                    {"detail": "Invalid request size or encoding."},
                    status_code=413,
                    headers={"Cache-Control": "no-store"},
                )
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Never echo the submitted credentials in a 422 response.
        return JSONResponse({"detail": "Check your input."}, status_code=422)

    @app.exception_handler(Rejected)
    async def denied(request: Request, exc: Rejected) -> JSONResponse:
        return JSONResponse({"detail": "Authentication failed."}, status_code=401)

    @app.exception_handler(SQLAlchemyError)
    @app.exception_handler(Unavailable)
    async def unavailable(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            {"detail": "Service temporarily unavailable."}, status_code=503
        )

    return app
