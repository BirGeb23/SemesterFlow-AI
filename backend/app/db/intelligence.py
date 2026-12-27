from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)

from app.db.academic import record

imports = record(
    "syllabus_imports",
    Column("course_id", Uuid, nullable=False),
    Column("assignment_id", Uuid),
    Column("source_digest", String(64)),
    Column("consent", String(64)),
    Column("upload_key", Uuid),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("user_id", "upload_key"),
    ForeignKeyConstraint(
        ["user_id", "course_id"], ["courses.user_id", "courses.id"], ondelete="CASCADE"
    ),
    ForeignKeyConstraint(
        ["user_id", "assignment_id"],
        ["assignments.user_id", "assignments.id"],
        ondelete="CASCADE",
    ),
)
proposals = record(
    "ai_proposals",
    Column("import_id", Uuid),
    Column("assignment_id", Uuid),
    Column("operation", String(20), nullable=False),
    Column("planning_revision", Integer, nullable=False),
    Column("payload", JSON, nullable=False),
    Column("receipts", JSON, nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("user_id", "import_id"),
    ForeignKeyConstraint(
        ["user_id", "import_id"],
        ["syllabus_imports.user_id", "syllabus_imports.id"],
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["user_id", "assignment_id"],
        ["assignments.user_id", "assignments.id"],
        ondelete="CASCADE",
    ),
)
