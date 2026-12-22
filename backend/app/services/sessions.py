import hashlib
import secrets
from collections import deque
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import monotonic
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import AuthSession, Preferences, User
from app.integrations.firebase import Identity, Unavailable
from app.repositories.identity import lock_identity

LIFETIME = timedelta(hours=24)
IDLE = timedelta(hours=2)
RECENT = timedelta(minutes=5)


class LoginLimit:
    """Single local process, one shared budget. Never trust forwarded IP headers."""

    def __init__(self) -> None:
        self.lock = Lock()
        self.events: deque[float] = deque()

    def check(self) -> None:
        with self.lock:
            now = monotonic()
            while self.events and self.events[0] <= now - 60:
                self.events.popleft()
            if len(self.events) >= 30:
                raise HTTPException(429, "Too many attempts. Try again in a minute.")
            self.events.append(now)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def issue(db: Session, provider: Identity, uid: str, old: str, now: datetime) -> str:
    user = lock_identity(db, uid)
    if user is None:
        try:
            with db.begin_nested():
                user = User(firebase_uid=uid)
                db.add(user)
                db.flush()
                db.add(Preferences(user_id=user.id))
        except IntegrityError:
            user = lock_identity(db, uid)
            if user is None:
                raise
    # Also check after acquiring the row lock, to reject a racing deletion.
    if user.account_status != "active" or not provider.active(uid, now.timestamp()):
        raise HTTPException(401, "Account unavailable")
    if old:
        db.execute(delete(AuthSession).where(AuthSession.token_digest == digest(old)))
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            user_id=user.id,
            token_digest=digest(token),
            created_at=now,
            last_seen_at=now,
            expires_at=now + LIFETIME,
        )
    )
    db.commit()
    return token


def resolve(
    db: Session, provider: Identity, token: str, now: datetime
) -> tuple[User, AuthSession]:
    denied = HTTPException(401, "Please sign in again.")
    if not token:
        raise denied
    row = db.execute(
        select(User, AuthSession)
        .join(AuthSession)
        .where(
            AuthSession.token_digest == digest(token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
            AuthSession.last_seen_at > now - IDLE,
            User.account_status == "active",
        )
        .with_for_update()
    ).first()
    if row is None:
        raise denied
    user, session = row
    if not provider.active(
        user.firebase_uid, session.created_at.replace(tzinfo=UTC).timestamp()
    ):
        session.revoked_at = now
        db.commit()
        raise denied
    session.last_seen_at = now
    return user, session


def finish_deletion(db: Session, provider: Identity, user_id: UUID) -> bool:
    try:
        user = db.get(User, user_id, with_for_update=True)
        if user is None or user.account_status != "deletion_pending":
            return False
        provider.delete(user.firebase_uid)
        db.delete(user)
        db.commit()
        return True
    except (Unavailable, SQLAlchemyError):
        db.rollback()
        return False


def request_deletion(
    db: Session, user: User, session: AuthSession, provider: Identity, now: datetime
) -> bool:
    if (
        not session.reauthenticated_at
        or session.reauthenticated_at.replace(tzinfo=UTC) <= now - RECENT
    ):
        raise HTTPException(403, "Confirm your identity again.")
    user_id = user.id
    user.account_status = "deletion_pending"
    db.execute(
        update(AuthSession).where(AuthSession.user_id == user_id).values(revoked_at=now)
    )
    db.commit()  # Commit the access barrier before contacting Firebase.
    return finish_deletion(db, provider, user_id)


def maintain(db: Session, provider: Identity, now: datetime) -> None:
    db.execute(
        delete(AuthSession).where(
            or_(
                AuthSession.revoked_at.is_not(None),
                AuthSession.expires_at <= now,
                AuthSession.last_seen_at <= now - IDLE,
            )
        )
    )
    pending = list(
        db.scalars(select(User.id).where(User.account_status == "deletion_pending"))
    )
    db.commit()
    for user_id in pending:
        finish_deletion(db, provider, user_id)
