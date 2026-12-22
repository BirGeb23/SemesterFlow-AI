"""Phase 2 identity, preferences, and revocable sessions."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def timestamps():
    return [
        sa.Column(
            name,
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )
        for name in ("created_at", "updated_at")
    ]


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("firebase_uid", sa.String(128), unique=True, nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("account_status", sa.String(24), nullable=False, index=True),
        sa.Column("planning_revision", sa.Integer(), nullable=False),
        *timestamps(),
        sa.CheckConstraint("account_status IN ('active','deletion_pending')"),
        sa.CheckConstraint("planning_revision >= 0"),
    )
    op.create_table(
        "student_preferences",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        *[
            sa.Column(k + "_minutes", sa.Integer(), nullable=False)
            for k in (
                "daily_limit",
                "minimum_session",
                "preferred_session",
                "maximum_session",
                "break",
            )
        ],
        *timestamps(),
        sa.CheckConstraint(
            "minimum_session_minutes BETWEEN 1 AND preferred_session_minutes"
        ),
        sa.CheckConstraint("preferred_session_minutes <= maximum_session_minutes"),
        sa.CheckConstraint("maximum_session_minutes <= daily_limit_minutes"),
        sa.CheckConstraint("daily_limit_minutes <= 1440"),
        sa.CheckConstraint("break_minutes BETWEEN 1 AND 1440"),
    )
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("token_digest", sa.String(64), unique=True, nullable=False),
        *[
            sa.Column(
                k,
                sa.DateTime(timezone=True),
                nullable=k in ("revoked_at", "reauthenticated_at"),
                index=k in ("expires_at", "last_seen_at", "revoked_at"),
            )
            for k in (
                "created_at",
                "expires_at",
                "last_seen_at",
                "revoked_at",
                "reauthenticated_at",
            )
        ],
        sa.CheckConstraint("expires_at > created_at"),
    )


def downgrade():
    for table in ("auth_sessions", "student_preferences", "users"):
        op.drop_table(table)
