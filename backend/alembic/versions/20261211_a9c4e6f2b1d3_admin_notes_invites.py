"""admin notes on customers; invite links for customers an admin creates

admin_notes has no tenant policy: only platform admin endpoints read it. kito_app has no grant beyond the
default, and no tenant route touches the table.

Revision ID: a9c4e6f2b1d3
Revises: f1a6c3d8e207
Create Date: 2026-12-11 20:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a9c4e6f2b1d3"
down_revision: str | None = "f1a6c3d8e207"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "admin_notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("accounts.id", ondelete="CASCADE",
                                                          name="fk_admin_notes_account_id_accounts"), nullable=False),
        sa.Column("author_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL",
                                                         name="fk_admin_notes_author_id_users"), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_admin_notes_account_id", "admin_notes", ["account_id"])
    op.execute("ALTER TABLE one_time_tokens DROP CONSTRAINT ck_one_time_tokens_purpose")
    op.execute("ALTER TABLE one_time_tokens ADD CONSTRAINT ck_one_time_tokens_purpose "
               "CHECK (purpose in ('verify_email','reset_password','invite'))")


def downgrade() -> None:
    op.execute("DELETE FROM one_time_tokens WHERE purpose = 'invite'")
    op.execute("ALTER TABLE one_time_tokens DROP CONSTRAINT ck_one_time_tokens_purpose")
    op.execute("ALTER TABLE one_time_tokens ADD CONSTRAINT ck_one_time_tokens_purpose "
               "CHECK (purpose in ('verify_email','reset_password'))")
    op.drop_index("ix_admin_notes_account_id", table_name="admin_notes")
    op.drop_table("admin_notes")
