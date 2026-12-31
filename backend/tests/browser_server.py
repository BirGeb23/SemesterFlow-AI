"""Only Playwright imports this factory. Session security always uses real UTC."""

from datetime import UTC, datetime

from fastapi import FastAPI, Request

from app.api.v1.schedule import clock
from app.core.config import Settings
from app.main import create_app


def create_browser_app() -> FastAPI:
    settings = Settings()
    if (
        settings.app_env != "test"
        or settings.db_target != "e2e"
        or settings.auth_mode != "emulator"
    ):
        raise RuntimeError("Browser tests require an isolated test database.")
    app = create_app()

    def frozen(request: Request) -> datetime:
        return datetime(
            2027,
            1,
            11,
            {"later": 13, "missed": 11}.get(request.headers.get("x-test-time", ""), 8),
            tzinfo=UTC,
        )

    app.dependency_overrides[clock] = frozen
    return app
