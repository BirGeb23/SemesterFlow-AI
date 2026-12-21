import asyncio

import httpx
import pytest

from app.main import create_app


@pytest.mark.parametrize("origin", ["http://localhost:3000", "https://other.invalid"])
def test_api(monkeypatch: pytest.MonkeyPatch, origin: str) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["http://localhost:3000"]')
    transport = httpx.ASGITransport(app=create_app())

    async def check() -> None:
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as api:
            res = await api.get("/api/v1/health", headers={"Origin": origin})
            assert res.status_code == 200
            assert res.headers["content-type"] == "application/json"
            assert res.json() == {"service": "semesterflow-api", "status": "ok"}
            allowed = res.headers.get("access-control-allow-origin")
            assert allowed == (origin if origin == "http://localhost:3000" else None)
            assert (await api.get("/api/v1/missing")).status_code == 404
            assert (await api.post("/api/v1/health")).status_code == 405

    asyncio.run(check())
