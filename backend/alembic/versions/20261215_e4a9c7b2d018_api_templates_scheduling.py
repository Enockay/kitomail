"""Email API phase 4: templates, and scheduled emails that can be canceled.

Revision ID: e4a9c7b2d018
Revises: d71b2c9e4f15
Create Date: 2026-12-15
"""
import sqlalchemy as sa
from alembic import op

from app.db.rls import enable_admin_policy, enable_rls

revision = "e4a9c7b2d018"
down_revision = "d71b2c9e4f15"
branch_labels = None
depends_on = None

OLD_CHECK = "ck_api_messages_ck_api_messages_status"


def upgrade() -> None:
    op.add_column("api_messages", sa.Column("scheduled_at", sa.DateTime(timezone=True)))
    op.add_column("api_messages", sa.Column("template", sa.String(80)))
    # The first Email API migration gave its name twice to the naming convention; this puts it right.
    op.drop_constraint(op.f(OLD_CHECK), "api_messages", type_="check")
    op.create_check_constraint(op.f("ck_api_messages_status"), "api_messages",
                               "status in ('scheduled','queued','sent','failed','canceled')")
    op.create_index("ix_api_messages_due", "api_messages", ["scheduled_at"],
                    postgresql_where=sa.text("status = 'scheduled'"))

    op.create_table(
        "api_templates",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("accounts.id", ondelete="RESTRICT",
                                                          name="fk_api_templates_account_id_accounts"),
                  nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("description", sa.String(300)),
        sa.Column("subject", sa.String(998), nullable=False),
        sa.Column("html", sa.Text()),
        sa.Column("text", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_api_templates_account_id", "api_templates", ["account_id"])
    op.create_index("uq_api_templates_name", "api_templates", ["account_id", "name"], unique=True)
    enable_rls(op, "api_templates")
    enable_admin_policy(op, "api_templates")


def downgrade() -> None:
    op.drop_table("api_templates")
    op.drop_index("ix_api_messages_due", "api_messages")
    op.execute("UPDATE api_messages SET status = 'failed' WHERE status IN ('scheduled', 'canceled')")
    op.drop_constraint(op.f("ck_api_messages_status"), "api_messages", type_="check")
    op.create_check_constraint(op.f(OLD_CHECK), "api_messages", "status in ('queued','sent','failed')")
    op.drop_column("api_messages", "template")
    op.drop_column("api_messages", "scheduled_at")
