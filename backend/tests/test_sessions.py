from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import AuthSession, Base, Preferences, User
from app.integrations.firebase import Unavailable
from app.schemas.identity import Credentials
from app.services.sessions import (
    IDLE,
    LIFETIME,
    LoginLimit,
    digest,
    issue,
    maintain,
    request_deletion,
    resolve,
)


class Fake:
    fail = False
    enabled = True

    def exchange(self, data: Credentials, register: bool) -> str:
        return "synthetic"

    def active(self, uid: str, issued: float) -> bool:
        return self.enabled

    def delete(self, uid: str) -> None:
        if self.fail:
            raise Unavailable


def unit_db() -> Session:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return Session(engine)


@pytest.mark.parametrize("elapsed", [IDLE, LIFETIME])
def test_expiry(elapsed: timedelta) -> None:
    with unit_db() as db:
        now = datetime.now(UTC)
        provider = Fake()
        token = issue(db, provider, "a", "", now)
        user, session = resolve(db, provider, token, now)
        assert session.token_digest == digest(token) and session.token_digest != token
        if elapsed == LIFETIME:
            session.last_seen_at = now + elapsed - timedelta(minutes=1)
        db.commit()
        with pytest.raises(HTTPException):
            resolve(db, provider, token, now + elapsed)
        maintain(db, provider, now + elapsed)
        assert db.scalar(select(func.count()).select_from(AuthSession)) == 0


def test_pending_deletion_and_retry() -> None:
    with unit_db() as db:
        now = datetime.now(UTC)
        provider = Fake()
        token = issue(db, provider, "a", "", now)
        other = issue(db, provider, "a", "", now)
        user, session = resolve(db, provider, token, now)
        session.reauthenticated_at = now - timedelta(minutes=6)
        with pytest.raises(HTTPException):
            request_deletion(db, user, session, provider, now)
        session.reauthenticated_at = now
        provider.fail = True
        assert not request_deletion(db, user, session, provider, now)
        assert user.account_status == "deletion_pending"
        for old in (token, other):
            with pytest.raises(HTTPException):
                resolve(db, provider, old, now)
        with pytest.raises(HTTPException):
            issue(db, provider, "a", "", now)
        provider.fail = False
        maintain(db, provider, now)
        assert db.scalar(select(User)) is None


def test_disabled_identity_and_transaction_rollback() -> None:
    with unit_db() as db:
        now = datetime.now(UTC)
        provider = Fake()
        token = issue(db, provider, "a", "", now)
        user, _ = resolve(db, provider, token, now)
        db.get_one(Preferences, user.id).break_minutes = 0
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        assert db.get_one(Preferences, user.id).break_minutes == 10
        provider.enabled = False
        with pytest.raises(HTTPException):
            resolve(db, provider, token, now)
        provider.enabled = True
        with pytest.raises(HTTPException):
            resolve(db, provider, token, now)


def test_rate_limit() -> None:
    limiter = LoginLimit()
    for _ in range(30):
        limiter.check()
    with pytest.raises(HTTPException) as err:
        limiter.check()
    assert err.value.status_code == 429


@pytest.mark.parametrize(
    "env,target,mode",
    [
        ("development", "dev", "emulator"),
        ("production", "dev", "emulator"),
        ("production", "dev", "disabled"),
        ("test", "dev", "emulator"),
        ("development", "test", "emulator"),
        ("production", "dev", "test"),
    ],
)
def test_modes(
    monkeypatch: pytest.MonkeyPatch, env: str, target: str, mode: str
) -> None:
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("DB_TARGET", target)
    monkeypatch.setenv("AUTH_MODE", mode)
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", '["https://example.test"]')
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    with pytest.raises(ValidationError):
        Settings()


def test_failure_after_provider_delete(monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy.exc import SQLAlchemyError

    with unit_db() as db:
        provider = Fake()
        now = datetime.now(UTC)
        token = issue(db, provider, "synthetic", "", now)
        user, session = resolve(db, provider, token, now)
        session.reauthenticated_at = now
        with monkeypatch.context() as patch:

            def fail_delete(row: User) -> None:
                raise SQLAlchemyError()

            patch.setattr(db, "delete", fail_delete)
            assert not request_deletion(db, user, session, provider, now)
        with pytest.raises(HTTPException):
            resolve(db, provider, token, now)
        maintain(db, provider, now)
        assert db.scalar(select(User)) is None
