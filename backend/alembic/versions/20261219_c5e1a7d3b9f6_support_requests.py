"""Support requests from the dashboard's Support button.

Revision ID: c5e1a7d3b9f6
Revises: b3d7e9f1a2c4
Create Date: 2026-12-19
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.db.rls import enable_admin_policy, enable_rls

revision = "c5e1a7d3b9f6"
down_revision = "b3d7e9f1a2c4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "support_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("accounts.id", ondelete="RESTRICT",
                                                          name="fk_support_requests_account_id_accounts"),
                  nullable=False),
        sa.Column("user_id", sa.Uuid()),
        sa.Column("user_email", postgresql.CITEXT(), nullable=False),
        sa.Column("user_name", sa.String(200)),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("topic", sa.String(32), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("page", sa.String(300)),
        sa.Column("status", sa.String(8), nullable=False, server_default="open"),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("closed_by", sa.Uuid()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind in ('question','idea')", name=op.f("ck_support_requests_kind")),
        sa.CheckConstraint("status in ('open','closed')", name=op.f("ck_support_requests_status")),
    )
    op.create_index("ix_support_requests_account_id", "support_requests", ["account_id"])
    op.create_index("ix_support_requests_status_created", "support_requests", ["status", "created_at"])
    enable_rls(op, "support_requests")
    enable_admin_policy(op, "support_requests")


def downgrade() -> None:
    op.drop_table("support_requests")
