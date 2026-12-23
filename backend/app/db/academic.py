from typing import Any
from uuid import uuid4

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Table,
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
assignments = record(
    "assignments",
    *label(),
    *parent("course_id", "courses"),
    Column("priority", String(8), nullable=False, server_default="normal"),
    Column("due_at", DateTime(timezone=True)),
    Column("due_zone", String(64)),
    Column("pending_due_date", Date),
    Column("initial_estimate_minutes", Integer),
    Column("completed_at", DateTime(timezone=True)),
    CheckConstraint("priority IN ('low','normal','high')"),
    CheckConstraint("initial_estimate_minutes>0"),
    CheckConstraint(
        "(due_at IS NULL AND due_zone IS NULL) OR (due_at IS NOT NULL "
        "AND due_zone IS NOT NULL AND pending_due_date IS NULL)"
    ),
    Index("ix_owner_due", "user_id", "due_at", "id"),
)
