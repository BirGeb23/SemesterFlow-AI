"""Run the same loopback Firebase contract on a test double and real PostgreSQL."""

import secrets
from collections.abc import Mapping

import httpx
import pytest
from sqlalchemy import create_engine, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.models import Base, Preferences, User
from app.integrations.firebase import Emulator
from app.main import create_app
from app.schemas.identity import Credentials


def synthetic() -> dict[str, str]:
    return {
        "email": secrets.token_hex(10) + "@example.test",
        "password": secrets.token_urlsafe(24),
    }


async def mutate(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    data: Mapping[str, str | int],
) -> httpx.Response:
    csrf = (await client.get("auth/csrf")).json()["csrf"]
    return await client.request(
        method,
        path,
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf},
        json=data,
    )


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize("storage", ["unit", "postgres"])
async def test_emulator_and_api(monkeypatch: pytest.MonkeyPatch, storage: str) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DB_TARGET", "test")
    monkeypatch.setenv("AUTH_MODE", "emulator")
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["http://localhost:3000"]')
    app = create_app()
    engine = app.state.engine
    if storage == "postgres":
        with engine.connect() as conn:
            assert (
                conn.exec_driver_sql("SELECT current_database()").scalar_one()
                == "semesterflow_test"
            )
            assert (
                conn.exec_driver_sql(
                    "SELECT version_num FROM alembic_version"
                ).scalar_one()
                == "0001"
            )
    else:
        app.state.engine.dispose()
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        with engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(engine)
        app.state.engine = engine
    provider: Emulator = app.state.provider
    transport = httpx.ASGITransport(app=app)
    url = "https://localhost:3000/api/v1/"
    registered: list[str] = []
    try:
        async with (
            httpx.AsyncClient(transport=transport, base_url=url) as a,
            httpx.AsyncClient(transport=transport, base_url=url) as b,
        ):
            assert (await a.get("me")).status_code == 401
            alice, bob = synthetic(), synthetic()
            assert (await a.post("auth/register", json=alice)).status_code == 403
            invalid = await mutate(
                a, "POST", "auth/register", alice | {"email": "blocked"}
            )
            assert invalid.status_code == 422 and alice["password"] not in invalid.text
            for client, credentials in [(a, alice), (b, bob)]:
                result = await mutate(client, "POST", "auth/register", credentials)
                assert result.status_code == 201
                registered.append(
                    provider.exchange(Credentials.model_validate(credentials), False)
                )
                cookie = result.headers["set-cookie"].lower()
                assert (
                    "httponly" in cookie
                    and "secure" in cookie
                    and "samesite=lax" in cookie
                )
            duplicate = await mutate(a, "POST", "auth/register", alice)
            bad = await mutate(
                a, "POST", "auth/login", alice | {"password": secrets.token_urlsafe(20)}
            )
            assert (
                duplicate.status_code == bad.status_code == 401
                and duplicate.json() == bad.json()
            )
            assert (
                await mutate(
                    b, "PATCH", "me", {"id": "other", "timezone": "Asia/Tokyo"}
                )
            ).status_code == 422
            assert (await b.get("me")).json()["timezone"] == "UTC"
            aid = (await a.get("me")).json()["id"]
            assert (await b.get("me")).json()["id"] != aid
            assert (await b.get("users/" + aid)).status_code == 404
            assert (
                await mutate(b, "PATCH", "me/preferences", {"user_id": aid})
            ).status_code == 422
            assert (
                await mutate(a, "PATCH", "me", {"timezone": "Invalid/Zone"})
            ).status_code == 422
            assert (
                await mutate(a, "PATCH", "me", {"timezone": "Africa/Addis_Ababa"})
            ).status_code == 200
            assert (
                await mutate(a, "PATCH", "me/preferences", {"break_minutes": 0})
            ).status_code == 422
            assert (
                await mutate(
                    a, "PATCH", "me/preferences", {"preferred_session_minutes": 100}
                )
            ).status_code == 422
            assert (
                await mutate(a, "PATCH", "me/preferences", {"break_minutes": 15})
            ).status_code == 200
            assert (await b.get("me/preferences")).json()["break_minutes"] == 10
            with Session(engine) as check:
                owner = check.scalars(
                    select(User).where(User.firebase_uid == registered[0])
                ).one()
                uid = owner.id
                check.get_one(Preferences, uid).break_minutes = 0
                with pytest.raises(IntegrityError):
                    check.commit()
                check.rollback()
                assert check.get_one(Preferences, uid).break_minutes == 15
            old = a.cookies["sf_session"]
            assert (await mutate(a, "POST", "auth/login", alice)).status_code == 200
            fresh = a.cookies["sf_session"]
            assert old != fresh
            for invalid_token in (old, secrets.token_urlsafe(32)):
                assert (
                    await a.get("me", headers={"cookie": "sf_session=" + invalid_token})
                ).status_code == 401
            assert (await a.get("me")).json()["timezone"] == "Africa/Addis_Ababa"
            assert (await a.get("me/preferences")).json()["break_minutes"] == 15
            assert (await mutate(a, "POST", "auth/logout", {})).status_code == 204
            assert (
                await a.get("me", headers={"cookie": "sf_session=" + fresh})
            ).status_code == 401
            assert (await mutate(a, "POST", "auth/login", alice)).status_code == 200
            confirmation = {"confirmation": "DELETE"}
            assert (await mutate(a, "DELETE", "me", confirmation)).status_code == 403
            assert (
                await mutate(a, "POST", "auth/reauthenticate", bob)
            ).status_code == 401
            assert (
                await mutate(a, "POST", "auth/reauthenticate", alice)
            ).status_code == 204
            assert (await mutate(a, "DELETE", "me", {})).status_code == 422
            assert (await mutate(a, "DELETE", "me", confirmation)).status_code == 204
            assert (await a.get("me")).status_code == 401
            assert (await mutate(a, "POST", "auth/login", alice)).status_code == 401
            assert (await b.get("me")).status_code == 200
    finally:
        for provider_uid in registered:
            provider.delete(provider_uid)
        with engine.begin() as cleanup:
            cleanup.execute(delete(User).where(User.firebase_uid.in_(registered)))
        engine.dispose()
        provider.close()


@pytest.mark.parametrize("fault", ["expired", "other_uid", "missing"])
def test_invalid_evidence(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    from app.integrations.firebase import Rejected, Unavailable

    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    adapter = Emulator()
    data = synthetic()
    response = httpx.Response(
        200,
        request=httpx.Request("POST", "http://localhost"),
        json={}
        if fault == "missing"
        else {"localId": "test", "idToken": secrets.token_urlsafe()},
    )
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: response)
    monkeypatch.setattr(
        adapter.client,
        "verify_id_token",
        lambda *args, **kwargs: {
            "uid": "other" if fault == "other_uid" else "test",
            "aud": "demo-semesterflow",
            "email": data["email"],
            "exp": 0 if fault == "expired" else 4102444800,
        },
    )
    try:
        with pytest.raises(Unavailable if fault == "missing" else Rejected):
            adapter.exchange(Credentials.model_validate(data), False)
    finally:
        adapter.close()
