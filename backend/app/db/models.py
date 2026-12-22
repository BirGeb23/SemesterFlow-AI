from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )


class User(Timestamps, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("account_status IN ('active','deletion_pending')"),
        CheckConstraint("planning_revision >= 0"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    firebase_uid: Mapped[str] = mapped_column(String(128), unique=True)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    account_status: Mapped[str] = mapped_column(
        String(24), default="active", index=True
    )
    planning_revision: Mapped[int] = mapped_column(default=0)


class Preferences(Timestamps, Base):
    __tablename__ = "student_preferences"
    __table_args__ = (
        CheckConstraint(
            "minimum_session_minutes BETWEEN 1 AND preferred_session_minutes"
        ),
        CheckConstraint("preferred_session_minutes <= maximum_session_minutes"),
        CheckConstraint("maximum_session_minutes <= daily_limit_minutes"),
        CheckConstraint("daily_limit_minutes <= 1440"),
        CheckConstraint("break_minutes BETWEEN 1 AND 1440"),
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    daily_limit_minutes: Mapped[int] = mapped_column(default=240)
    minimum_session_minutes: Mapped[int] = mapped_column(default=25)
    preferred_session_minutes: Mapped[int] = mapped_column(default=50)
    maximum_session_minutes: Mapped[int] = mapped_column(default=90)
    break_minutes: Mapped[int] = mapped_column(default=10)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (CheckConstraint("expires_at > created_at"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime]
    expires_at: Mapped[datetime] = mapped_column(index=True)
    last_seen_at: Mapped[datetime] = mapped_column(index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(index=True)
    reauthenticated_at: Mapped[datetime | None]
