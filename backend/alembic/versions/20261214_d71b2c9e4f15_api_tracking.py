"""Email API phase 2: per-recipient events, suppression list, webhooks, and pausing an account's API sending.

Revision ID: d71b2c9e4f15
Revises: c3e8a1f5d702
Create Date: 2026-12-14
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.db.rls import enable_admin_policy, enable_rls

revision = "d71b2c9e4f15"
down_revision = "c3e8a1f5d702"
branch_labels = None
depends_on = None

TABLES = ("api_events", "api_suppressions", "api_webhooks")


def _account(table: str) -> sa.Column:
    return sa.Column("account_id", sa.Uuid(), sa.ForeignKey("accounts.id", ondelete="RESTRICT",
                                                             name=f"fk_{table}_account_id_accounts"), nullable=False)


def _created() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def upgrade() -> None:
    op.add_column("accounts", sa.Column("api_paused_at", sa.DateTime(timezone=True)))
    op.add_column("accounts", sa.Column("api_paused_reason", sa.String(300)))

    for col in ("delivered", "bounced", "complained"):
        op.add_column("api_messages", sa.Column(col, sa.Integer(), nullable=False, server_default="0"))
    op.add_column("api_messages", sa.Column("suppressed", postgresql.JSONB(), nullable=False, server_default="[]"))

    op.create_table(
        "api_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _account("api_events"),
        sa.Column("message_id", sa.Uuid(), sa.ForeignKey("api_messages.id", ondelete="CASCADE",
                                                          name="fk_api_events_message_id_api_messages"),
                  nullable=False),
        sa.Column("recipient", postgresql.CITEXT(), nullable=False),
        sa.Column("type", sa.String(12), nullable=False),
        sa.Column("status_code", sa.String(16)),
        sa.Column("detail", sa.Text()),
        _created(),
        sa.CheckConstraint("type in ('delivered','bounced','deferred','complained','suppressed')",
                           name="ck_api_events_type"),
    )
    op.create_index("ix_api_events_account_id", "api_events", ["account_id"])
    op.create_index("ix_api_events_message_id", "api_events", ["message_id"])
    op.create_index("ix_api_events_account_created", "api_events", ["account_id", "created_at"])

    op.create_table(
        "api_suppressions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _account("api_suppressions"),
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("reason", sa.String(10), nullable=False),
        sa.Column("detail", sa.Text()),
        sa.Column("message_id", sa.Uuid(), sa.ForeignKey("api_messages.id", ondelete="SET NULL",
                                                          name="fk_api_suppressions_message_id_api_messages")),
        _created(),
        sa.CheckConstraint("reason in ('bounce','complaint','manual')", name="ck_api_suppressions_reason"),
    )
    op.create_index("ix_api_suppressions_account_id", "api_suppressions", ["account_id"])
    op.create_index("uq_api_suppressions_email", "api_suppressions", ["account_id", "email"], unique=True)

    op.create_table(
        "api_webhooks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _account("api_webhooks"),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("secret", sa.String(80), nullable=False),
        sa.Column("events", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        _created(),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text()),
        sa.Column("last_error_at", sa.DateTime(timezone=True)),
        sa.Column("failures", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_api_webhooks_account_id", "api_webhooks", ["account_id"])

    for table in TABLES:
        enable_rls(op, table)
        enable_admin_policy(op, table)


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
    op.drop_column("api_messages", "suppressed")
    for col in ("complained", "bounced", "delivered"):
        op.drop_column("api_messages", col)
    op.drop_column("accounts", "api_paused_reason")
    op.drop_column("accounts", "api_paused_at")
