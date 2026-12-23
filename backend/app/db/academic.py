from typing import Any
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    String,
    Table,
    Time,
    UniqueConstraint,
    Uuid,
    func,
)

from app.db.models import Base


def record(name: str, *items: Any) -> Table:
    return Table(
        name,
        Base.metadata,
        Column("id", Uuid, primary_key=True, default=uuid4),
        Column(
            "user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        Column("creation_key", Uuid, nullable=False),
        Column("fingerprint", String(64), nullable=False),
        Column("revision", Integer, nullable=False, server_default="1"),
        Column(
            "created_at",
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        ),
        UniqueConstraint("user_id", "creation_key"),
        UniqueConstraint("user_id", "id"),
        CheckConstraint("revision > 0"),
        *items,
    )


def label() -> tuple[Any, ...]:
    return (
        Column("title", String(200), nullable=False),
        CheckConstraint("length(trim(title))>0"),
        Column("archived_at", DateTime(timezone=True)),
    )


def parent(field: str, table: str) -> tuple[Any, ...]:
    return (
        Column(field, Uuid, nullable=False),
        ForeignKeyConstraint(
            ["user_id", field], [table + ".user_id", table + ".id"], ondelete="CASCADE"
        ),
        Index("ix_" + table + "_children_" + field, "user_id", field),
    )


terms = record(
    "academic_terms",
    *label(),
    Column("starts_on", Date, nullable=False),
    Column("ends_on", Date, nullable=False),
    CheckConstraint("starts_on<=ends_on"),
)
courses = record(
    "courses",
    *label(),
    *parent("term_id", "academic_terms"),
    Column("code", String(40)),
)


def budget() -> tuple[Any, ...]:
    return (
        Column("initial_estimate_minutes", Integer),
        Column("completed_at", DateTime(timezone=True)),
        Column("remaining_estimate_minutes", Integer),
        Column("baseline_sequence", BigInteger),
        Column(
            "baseline_actual_minutes", BigInteger, server_default="0", nullable=False
        ),
        CheckConstraint(
            "initial_estimate_minutes>0 AND remaining_estimate_minutes>0 "
            "AND baseline_actual_minutes>=0"
        ),
    )


assignments = record(
    "assignments",
    *label(),
    *parent("course_id", "courses"),
    Column("priority", String(8), nullable=False, server_default="normal"),
    Column("due_at", DateTime(timezone=True)),
    Column("due_zone", String(64)),
    Column("pending_due_date", Date),
    *budget(),
    CheckConstraint("priority IN ('low','normal','high')"),
    CheckConstraint(
        "(due_at IS NULL AND due_zone IS NULL) OR (due_at IS NOT NULL "
        "AND due_zone IS NOT NULL AND pending_due_date IS NULL)"
    ),
    Index("ix_owner_due", "user_id", "due_at", "id"),
)

work_logs = record(
    "work_logs",
    *parent("assignment_id", "assignments"),
    Column("sequence", BigInteger, Identity(always=True), unique=True, nullable=False),
    Column("actual_minutes", Integer, nullable=False),
    Column("worked_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("actual_minutes>0"),
)

assignments.append_column(
    Column("estimate_mode", String(8), server_default="whole", nullable=False)
)
assignments.append_constraint(
    CheckConstraint("estimate_mode in ('whole','steps')", name="ck_estimate_mode")
)
subtasks = record(
    "subtasks",
    *label(),
    *budget(),
    Column("assignment_id", Uuid, nullable=False),
    ForeignKeyConstraint(
        ["user_id", "assignment_id"],
        ["assignments.user_id", "assignments.id"],
        ondelete="CASCADE",
    ),
    Column("display_order", Integer, nullable=False),
    CheckConstraint("display_order>=0"),
    UniqueConstraint("user_id", "assignment_id", "id"),
    Index("ix_steps_order", "user_id", "assignment_id", "display_order", "id"),
)


def step_fk(name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["user_id", "assignment_id", name],
        ["subtasks.user_id", "subtasks.assignment_id", "subtasks.id"],
        name="fk_step_" + name,
        ondelete="CASCADE",
    )


work_logs.append_column(Column("subtask_id", Uuid))
work_logs.append_constraint(step_fk("subtask_id"))
Index("ix_step_logs", work_logs.c.user_id, work_logs.c.subtask_id)
edges = Table(
    "subtask_dependencies",
    Base.metadata,
    Column("user_id", Uuid, primary_key=True),
    Column("assignment_id", Uuid, primary_key=True),
    Column("dependent_id", Uuid, primary_key=True),
    Column("prerequisite_id", Uuid, primary_key=True),
    step_fk("dependent_id"),
    step_fk("prerequisite_id"),
    CheckConstraint("dependent_id<>prerequisite_id"),
    Index("ix_prerequisite", "user_id", "assignment_id", "prerequisite_id"),
)

rules = record(
    "availability_rules",
    Column("weekday", Integer, nullable=False),
    Column("local_start", Time, nullable=False),
    Column("local_end", Time, nullable=False),
    Column("ends_next_day", Boolean, nullable=False),
    Column("zone", String(64), nullable=False),
    Column("effective_from", Date, nullable=False),
    Column("effective_until", Date),
    Column("kind", String(16), nullable=False),
    CheckConstraint("weekday BETWEEN 0 AND 6"),
    CheckConstraint("effective_until>=effective_from"),
    CheckConstraint(
        "(ends_next_day AND local_end<local_start) OR "
        "(NOT ends_next_day AND local_end>local_start)"
    ),
    CheckConstraint("kind IN ('available','sleep','essential','break')"),
    Index("ix_owner_week", "user_id", "weekday", "effective_from"),
)
commitments = record(
    "commitments",
    Column("starts_at", DateTime(timezone=True), nullable=False),
    Column("ends_at", DateTime(timezone=True), nullable=False),
    Column("zone", String(64), nullable=False),
    Column("kind", String(16), nullable=False),
    CheckConstraint("ends_at>starts_at"),
    CheckConstraint("kind IN ('essential','break','unavailable')"),
    Index("ix_owner_starts", "user_id", "starts_at"),
)
