"""Version content is append-only. State and session locks are separate metadata."""

from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    func,
    text,
)

from app.db.academic import record
from app.db.models import Base

events = record(
    "recovery_events",
    Column("base_id", Uuid, nullable=False),
    Column("evidence", JSON, nullable=False),
    Column("digest", String(64), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("decision_key", Uuid),
    Column("decision_hash", String(64)),
    Column("receipt", JSON(none_as_null=True)),
    Column("purge_after", DateTime(timezone=True)),
    UniqueConstraint("user_id", "decision_key"),
    ForeignKeyConstraint(
        ["user_id", "base_id"],
        ["schedule_versions.user_id", "schedule_versions.id"],
        use_alter=True,
        name="fk_recovery_base",
        deferrable=True,
        initially="DEFERRED",
    ),
)

versions = record(
    "schedule_versions",
    Column("event_id", Uuid),
    Column("strategy", String(12)),
    ForeignKeyConstraint(
        ["user_id", "event_id"],
        ["recovery_events.user_id", "recovery_events.id"],
        name="fk_recovery_option",
        deferrable=True,
        initially="DEFERRED",
    ),
    UniqueConstraint("event_id", "strategy", name="uq_strategy"),
    CheckConstraint("(event_id IS NULL) = (strategy IS NULL)"),
    Column("state", String(16), nullable=False, server_default="draft"),
    Column("base_id", Uuid),
    Column("planning_revision", Integer, nullable=False),
    Column("engine", String(48), nullable=False),
    Column("tz_source", String(100), nullable=False),
    Column("snapshot", JSON, nullable=False),
    Column("result", JSON, nullable=False),
    Column("input_digest", String(64), nullable=False),
    Column("content_digest", String(64), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("decided_at", DateTime(timezone=True)),
    Column("decision_key", Uuid),
    Column("decision_hash", String(64)),
    CheckConstraint("state IN ('draft','active','superseded','rejected')"),
    UniqueConstraint("user_id", "decision_key"),
    ForeignKeyConstraint(
        ["user_id", "base_id"],
        ["schedule_versions.user_id", "schedule_versions.id"],
        deferrable=True,
        initially="DEFERRED",
    ),
    Index(
        "uq_active_schedule",
        "user_id",
        unique=True,
        postgresql_where=text("state='active'"),
        sqlite_where=text("state='active'"),
    ),
    Index("ix_schedule_expiry", "state", "expires_at"),
)

sessions = Table(
    "study_sessions",
    Base.metadata,
    Column("id", Uuid, primary_key=True, default=uuid4),
    Column("user_id", Uuid, nullable=False),
    Column("version_id", Uuid, nullable=False),
    Column("assignment_id", Uuid, nullable=False),
    Column("subtask_id", Uuid),
    Column("logical_key", String(64), nullable=False),
    Column("starts_at", DateTime(timezone=True), nullable=False),
    Column("ends_at", DateTime(timezone=True), nullable=False),
    Column("locked", Boolean, nullable=False),
    Column("revision", Integer, nullable=False, server_default="1"),
    Column(
        "created_at", DateTime(timezone=True), server_default=func.now(), nullable=False
    ),
    CheckConstraint("ends_at>starts_at AND revision>0"),
    CheckConstraint(
        "date_trunc('minute',starts_at)=starts_at AND "
        "date_trunc('minute',ends_at)=ends_at"
    ).ddl_if(dialect="postgresql"),
    UniqueConstraint("version_id", "logical_key"),
    ForeignKeyConstraint(
        ["user_id", "version_id"],
        ["schedule_versions.user_id", "schedule_versions.id"],
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["user_id", "assignment_id"],
        ["assignments.user_id", "assignments.id"],
        deferrable=True,
        initially="DEFERRED",
    ),
    ForeignKeyConstraint(
        ["user_id", "assignment_id", "subtask_id"],
        ["subtasks.user_id", "subtasks.assignment_id", "subtasks.id"],
        deferrable=True,
        initially="DEFERRED",
    ),
    Index("ix_sessions_version", "user_id", "version_id", "starts_at"),
    Index("ix_sessions_target", "user_id", "assignment_id", "subtask_id"),
)
