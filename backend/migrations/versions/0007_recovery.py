"""recovery

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-25 22:06:11.462504

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "recovery_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("creation_key", sa.Uuid(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("base_id", sa.Uuid(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decision_key", sa.Uuid(), nullable=True),
        sa.Column("decision_hash", sa.String(length=64), nullable=True),
        sa.Column("receipt", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("purge_after", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("revision > 0"),
        sa.ForeignKeyConstraint(
            ["user_id", "base_id"],
            ["schedule_versions.user_id", "schedule_versions.id"],
            name="fk_recovery_base",
            initially="DEFERRED",
            deferrable=True,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "creation_key"),
        sa.UniqueConstraint("user_id", "decision_key"),
        sa.UniqueConstraint("user_id", "id"),
    )
    op.add_column("schedule_versions", sa.Column("event_id", sa.Uuid(), nullable=True))
    op.add_column(
        "schedule_versions", sa.Column("strategy", sa.String(length=12), nullable=True)
    )
    op.create_check_constraint(
        "ck_group", "schedule_versions", "(event_id IS NULL) = (strategy IS NULL)"
    )
    op.create_unique_constraint(
        "uq_strategy", "schedule_versions", ["event_id", "strategy"]
    )
    op.create_foreign_key(
        "fk_recovery_option",
        "schedule_versions",
        "recovery_events",
        ["user_id", "event_id"],
        ["user_id", "id"],
        initially="DEFERRED",
        deferrable=True,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        "DELETE FROM schedule_versions WHERE event_id IS NOT NULL AND state = 'draft'"
    )
    op.drop_constraint("ck_group", "schedule_versions", type_="check")
    op.drop_constraint("fk_recovery_option", "schedule_versions", type_="foreignkey")
    op.drop_constraint("uq_strategy", "schedule_versions", type_="unique")
    op.drop_column("schedule_versions", "strategy")
    op.drop_column("schedule_versions", "event_id")
    op.drop_table("recovery_events")
