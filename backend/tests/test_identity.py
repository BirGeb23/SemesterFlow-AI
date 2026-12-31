"""Run the same loopback Firebase contract on a test double and real PostgreSQL."""

import secrets
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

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
    data: Mapping[str, Any],
) -> httpx.Response:
    csrf = (await client.get("auth/csrf")).json()["csrf"]
    return await client.request(
        method,
        path,
        headers={
            "Origin": "http://localhost:3000",
            "X-CSRF-Token": csrf,
            "Idempotency-Key": str(uuid4()),
        },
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
                == "0008"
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
            assert (await a.get("risks")).status_code == 401
            attempt = {"calls": [{"id": "a", "name": "get_available_time", "args": {}}]}
            assert (await mutate(a, "POST", "agent/mock", attempt)).status_code == 401
            malformed = await a.get("auth/csrf", headers={"cookie": "sf_csrf=bad"})
            assert len(malformed.json()["csrf"]) == 43
            alice, bob = synthetic(), synthetic()
            assert (await a.post("auth/register", json=alice)).status_code == 403
            invalid = await mutate(
                a, "POST", "auth/register", alice | {"email": "blocked"}
            )
            assert invalid.status_code == 422 and alice["password"] not in invalid.text
            for client, credentials in [(a, alice), (b, bob)]:
                result = await mutate(client, "POST", "auth/register", credentials)
                assert result.status_code == 201
                check_risk = await client.get("risks")
                assert check_risk.status_code == 200
                assert check_risk.headers["cache-control"] == "no-store"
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
            assert (
                await mutate(a, "POST", "auth/reauthenticate", bob)
            ).status_code == 401
            assert (await mutate(a, "DELETE", "me", confirmation)).status_code == 403
            assert (
                await mutate(a, "POST", "auth/reauthenticate", alice)
            ).status_code == 204
            assert (await mutate(a, "DELETE", "me", {})).status_code == 422
            assert (await mutate(a, "DELETE", "me", confirmation)).status_code == 204
            assert (await a.get("me")).status_code == 401
            assert (await a.get("risks")).status_code == 401
            attempt = {"calls": [{"id": "a", "name": "get_available_time", "args": {}}]}
            assert (await mutate(a, "POST", "agent/mock", attempt)).status_code == 401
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


@pytest.mark.anyio
async def test_postgres_restart_expiry_and_recovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fresh app, engine and provider. Only change records owned by this test."""
    from datetime import UTC, datetime, timedelta

    from app.db.models import AuthSession
    from app.integrations.firebase import Unavailable
    from app.services.sessions import digest, finish_deletion

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DB_TARGET", "test")
    monkeypatch.setenv("AUTH_MODE", "emulator")
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["http://localhost:3000"]')
    app = create_app()
    base = "https://localhost:3000/api/v1/"
    account = synthetic()
    uid = None
    try:
        with app.state.engine.connect() as conn:
            assert (
                conn.exec_driver_sql("SELECT current_database()").scalar_one()
                == "semesterflow_test"
            )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=base
        ) as first:
            assert (
                await mutate(first, "POST", "auth/register", account)
            ).status_code == 201
            uid = app.state.provider.exchange(
                Credentials.model_validate(account), False
            )
            profile = (await first.get("me")).json()
            assert (
                await mutate(first, "PATCH", "me/preferences", {"break_minutes": 19})
            ).status_code == 200
            cookies = first.cookies
        app.state.engine.dispose()
        app.state.provider.close()
        app = create_app()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=base, cookies=cookies
        ) as client:
            assert (await client.get("me")).json() == profile
            assert (await client.get("me/preferences")).json()["break_minutes"] == 19
            from app.api.v1.schedule import clock

            app.dependency_overrides[clock] = lambda: datetime(
                2027, 1, 11, 8, tzinfo=UTC
            )
            await populate(client)
            for reason in ("idle", "absolute", "revoked"):
                now = datetime.now(UTC)
                with Session(app.state.engine) as db:
                    owner = db.scalars(
                        select(User).where(User.firebase_uid == uid)
                    ).one()
                    owner_id = owner.id
                    row = db.scalars(
                        select(AuthSession).where(
                            AuthSession.user_id == owner_id,
                            AuthSession.token_digest
                            == digest(client.cookies["sf_session"]),
                        )
                    ).one()
                    if reason == "idle":
                        row.created_at = now - timedelta(hours=3)
                        row.last_seen_at = now - timedelta(hours=2)
                    elif reason == "absolute":
                        row.created_at = now - timedelta(hours=24)
                        row.expires_at = now
                    else:
                        row.revoked_at = now
                    db.commit()
                assert (await client.get("me")).status_code == 401
                attempt = {
                    "calls": [{"id": "a", "name": "get_available_time", "args": {}}]
                }
                assert (
                    await mutate(client, "POST", "agent/mock", attempt)
                ).status_code == 401
                assert (
                    await mutate(client, "POST", "auth/login", account)
                ).status_code == 200
            assert (
                await mutate(client, "POST", "auth/reauthenticate", account)
            ).status_code == 204

            def offline(subject: str) -> None:
                raise Unavailable

            prior = client.cookies["sf_session"]
            with monkeypatch.context() as patch:
                patch.setattr(app.state.provider, "delete", offline)
                assert (
                    await mutate(client, "DELETE", "me", {"confirmation": "DELETE"})
                ).status_code == 202
            assert (
                await client.get("me", headers={"Cookie": "sf_session=" + prior})
            ).status_code == 401
            assert (
                await mutate(client, "POST", "auth/login", account)
            ).status_code == 401
            with Session(app.state.engine) as db:
                assert db.get_one(User, owner_id).account_status == "deletion_pending"

                tables = [
                    t
                    for t in Base.metadata.tables.values()
                    if t.name not in {"users", "student_preferences", "auth_sessions"}
                ]
                assert len(tables) == 13
                for table in tables:
                    assert (
                        db.scalar(
                            select(table.c.user_id).where(table.c.user_id == owner_id)
                        )
                        == owner_id
                    )

                # Fail the real test transaction after Firebase has deleted the user.
                # No schema changes or effects on other owners.
                def interrupt_local_delete(row: User) -> None:
                    assert row.id == owner_id
                    db.connection().exec_driver_sql("SELECT 1 / 0")

                with monkeypatch.context() as patch:
                    patch.setattr(db, "delete", interrupt_local_delete)
                    assert not finish_deletion(db, app.state.provider, owner_id)
                assert db.get_one(User, owner_id).account_status == "deletion_pending"
                assert not app.state.provider.active(uid, datetime.now(UTC).timestamp())
                assert finish_deletion(db, app.state.provider, owner_id)
            with Session(app.state.engine) as db:
                for table in tables:
                    assert (
                        db.scalar(
                            select(table.c.user_id).where(table.c.user_id == owner_id)
                        )
                        is None
                    )
                assert db.get(User, owner_id) is None
                assert db.get(Preferences, owner_id) is None
                assert (
                    db.scalar(
                        select(AuthSession).where(AuthSession.user_id == owner_id)
                    )
                    is None
                )
            assert (
                await mutate(client, "POST", "auth/login", account)
            ).status_code == 401
    finally:
        if uid:
            app.state.provider.delete(uid)
            with app.state.engine.begin() as conn:
                conn.execute(delete(User).where(User.firebase_uid == uid))
        app.state.engine.dispose()
        app.state.provider.close()


async def populate(client: httpx.AsyncClient) -> None:
    async def add(path: str, **values: Any) -> Any:
        response = await mutate(client, "POST", path, values)
        assert response.status_code == 201
        return response.json()

    t = await add("terms", title="Spring", starts_on="2027-01-01", ends_on="2027-04-30")
    c = await add("courses", term_id=t["id"], title="Lab")
    a = await add(
        "assignments",
        course_id=c["id"],
        title="Report",
        deadline=dict(day="2027-04-15", clock="12:00", zone="UTC"),
    )
    path = "assignments/" + a["id"]
    await add("syllabus-imports", course_id=c["id"])
    await add(
        path + "/estimate",
        revision=1,
        title="Report",
        consent=True,
        model="gemini-3.5-flash-lite",
        prompt="academic-1",
    )
    steps = await add(
        path + "/subtasks",
        revision=1,
        confirmed=True,
        revise_balance=True,
        steps=[
            dict(title="A", initial_estimate_minutes=75),
            dict(title="B", initial_estimate_minutes=60),
        ],
    )
    edge = "subtasks/" + steps[1]["id"] + "/dependencies"
    assert (
        await mutate(
            client, "PUT", edge, dict(revision=1, prerequisites=[steps[0]["id"]])
        )
    ).status_code == 200
    await add(
        path + "/work-logs", revision=3, subtask_id=steps[0]["id"], actual_minutes=15
    )
    await add(
        "commitments",
        kind="essential",
        start=dict(day="2027-01-01", clock="11:00", zone="UTC"),
        end=dict(day="2027-01-01", clock="12:00", zone="UTC"),
    )
    rev = (await client.get("availability")).json()["revision"]
    rule = dict(
        weekday=1,
        kind="sleep",
        local_start="23:00",
        local_end="07:00",
        ends_next_day=True,
        zone="UTC",
        effective_from="2027-01-01",
    )
    assert (
        await mutate(
            client,
            "PUT",
            "availability",
            dict(
                revision=rev,
                rules=[
                    rule,
                    dict(
                        rule,
                        weekday=0,
                        kind="available",
                        local_start="10:00",
                        local_end="15:00",
                        ends_next_day=False,
                    ),
                ],
            ),
        )
    ).status_code == 200
    assert (
        await mutate(client, "PATCH", "me", {"timezone": "Asia/Tokyo"})
    ).status_code == 200
    snapshot = (await client.get("workspace")).json()
    assert snapshot["assignments"][0]["due_at"] == a["due_at"]
    assert snapshot["me"]["break_minutes"] == 19

    plan = await add("schedules/generate", days=7)
    assert len(plan["sessions"]) >= 2
    assert (
        await mutate(
            client,
            "POST",
            "schedules/" + plan["id"] + "/activate",
            dict(digest=plan["digest"]),
        )
    ).status_code == 200
    assert (
        await mutate(client, "PATCH", "me/preferences", dict(break_minutes=20))
    ).status_code == 200
    assert (await client.get("schedules/current")).json()["stale"]
    event = await add(
        "recovery/preview",
        days=7,
        base_id=plan["id"],
        reason="multiple",
        revision=(await client.get("availability")).json()["revision"],
    )
    assert event["options"]


@pytest.mark.anyio
@pytest.mark.parametrize("fault", ["success", "revoke", "erase", "restart"])
async def test_authenticated_draft_boundary(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    from datetime import UTC, datetime

    from app.api.v1 import proposals
    from app.api.v1.schedule import clock
    from app.db.models import AuthSession
    from app.db.schedule import versions
    from app.scheduling.engine import generate
    from app.scheduling.model import Proposal, Snapshot
    from app.services.sessions import digest

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DB_TARGET", "test")
    monkeypatch.setenv("AUTH_MODE", "emulator")
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["http://localhost:3000"]')
    app = create_app()
    app.dependency_overrides[clock] = lambda: datetime(2027, 1, 11, 8, tzinfo=UTC)
    account = synthetic()
    uid = None
    base = "https://localhost:3000/api/v1/"
    key = str(uuid4())
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=base
        ) as client:
            assert (
                await mutate(client, "POST", "auth/register", account)
            ).status_code == 201
            uid = app.state.provider.exchange(
                Credentials.model_validate(account), False
            )
            term = (
                await mutate(
                    client,
                    "POST",
                    "terms",
                    dict(title="Term", starts_on="2027-01-01", ends_on="2027-05-31"),
                )
            ).json()
            course = (
                await mutate(
                    client, "POST", "courses", dict(title="Lab", term_id=term["id"])
                )
            ).json()
            assert (
                await mutate(
                    client,
                    "POST",
                    "assignments",
                    dict(
                        title="Report",
                        course_id=course["id"],
                        initial_estimate_minutes=60,
                        deadline=dict(day="2027-01-13", clock="15:00", zone="UTC"),
                    ),
                )
            ).status_code == 201
            rev = (await client.get("availability")).json()["revision"]
            intent = dict(
                revision=rev,
                base_id=None,
                call=dict(id="first", name="generate_schedule", args=dict(days=7)),
            )

            async def post(path: str, body: Any) -> httpx.Response:
                csrf = (await client.get("auth/csrf")).json()["csrf"]
                return await client.post(
                    "agent/" + path,
                    json=body,
                    headers={
                        "origin": "http://localhost:3000",
                        "X-CSRF-Token": csrf,
                        "Idempotency-Key": key,
                    },
                )

            scope = await post("proposal-scope", intent)
            assert scope.status_code == 200
            assert (
                await client.post("agent/proposal-intents", json=scope.json())
            ).status_code == 403
            token = digest(client.cookies["sf_session"])

            def race(s: Snapshot) -> Proposal:
                result = generate(s)
                with Session(app.state.engine) as db:
                    if fault == "revoke":
                        row = db.scalars(
                            select(AuthSession).where(AuthSession.token_digest == token)
                        ).one()
                        row.revoked_at = datetime.now(UTC)
                    elif fault == "erase":
                        db.execute(delete(User).where(User.firebase_uid == uid))
                    db.commit()
                return result

            monkeypatch.setattr(proposals, "generate", race)
            response = await post("proposal-intents", scope.json())
            if fault in ("erase", "revoke"):
                assert response.status_code == 401
                with Session(app.state.engine) as db:
                    assert (
                        db.scalar(
                            select(versions.c.id).where(versions.c.creation_key == key)
                        )
                        is None
                    )
                return
            assert response.status_code == 200
            if fault == "restart":
                app.state.provider.close()
                app.state.engine.dispose()
                app = create_app()
                app.dependency_overrides[clock] = lambda: datetime(
                    2027, 1, 11, 8, tzinfo=UTC
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url=base,
                    cookies=client.cookies,
                ) as fresh:
                    lookup = await mutate(
                        fresh,
                        "POST",
                        "agent/proposal-status",
                        dict(name="generate_schedule", operation=key),
                    )
                    assert lookup.json()["receipt"] == response.json()["receipt"]
    finally:
        if uid:
            app.state.provider.delete(uid)
            with app.state.engine.begin() as db:
                db.execute(delete(User).where(User.firebase_uid == uid))
        app.state.provider.close()
        app.state.engine.dispose()
