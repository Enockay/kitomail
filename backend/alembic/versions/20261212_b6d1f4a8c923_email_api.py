"""email API: api_keys, api_messages, per-plan daily API email limit

Revision ID: b6d1f4a8c923
Revises: a9c4e6f2b1d3
Create Date: 2026-12-12 10:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.db.rls import enable_admin_policy, enable_rls

revision: str = "b6d1f4a8c923"
down_revision: str | None = "a9c4e6f2b1d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# A key is checked before the tenant is known: this answers only "which account and key", like setup links.
API_KEY_LOOKUP_SQL = """
CREATE OR REPLACE FUNCTION api_key_account(p_key_hash text) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT account_id FROM api_keys WHERE key_hash = p_key_hash AND revoked_at IS NULL
$$;
REVOKE ALL ON FUNCTION api_key_account(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION api_key_account(text) TO kito_app;
"""


def upgrade() -> None:
    op.add_column("plans", sa.Column("api_emails_per_day", sa.Integer(), server_default="1000", nullable=False))
    op.execute("UPDATE plans SET api_emails_per_day = 100 WHERE code = 'trial'")

    # api_keys exists from the initial schema (unused until now): add the domain restriction and author.
    op.add_column("api_keys", sa.Column("domain_id", sa.Uuid(), sa.ForeignKey(
        "domains.id", ondelete="CASCADE", name="fk_api_keys_domain_id_domains"), nullable=True))
    op.add_column("api_keys", sa.Column("created_by", sa.Uuid(), nullable=True))

    op.create_table(
        "api_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("accounts.id", ondelete="RESTRICT",
                                                          name="fk_api_messages_account_id_accounts"), nullable=False),
        sa.Column("api_key_id", sa.Uuid(), sa.ForeignKey("api_keys.id", ondelete="SET NULL",
                                                          name="fk_api_messages_api_key_id_api_keys"), nullable=True),
        sa.Column("domain_id", sa.Uuid(), sa.ForeignKey("domains.id", ondelete="CASCADE",
                                                         name="fk_api_messages_domain_id_domains"), nullable=False),
        sa.Column("from_email", postgresql.CITEXT(), nullable=False),
        sa.Column("from_name", sa.String(200), nullable=True),
        sa.Column("to", postgresql.JSONB(), nullable=False),
        sa.Column("cc", postgresql.JSONB(), nullable=False),
        sa.Column("bcc", postgresql.JSONB(), nullable=False),
        sa.Column("reply_to", postgresql.CITEXT(), nullable=True),
        sa.Column("subject", sa.String(998), nullable=False),
        sa.Column("tags", postgresql.JSONB(), nullable=False),
        sa.Column("recipients", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=True),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("queue_id", sa.String(40), nullable=True),
        sa.Column("idempotency_key", sa.String(200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status in ('queued','sent','failed')", name="ck_api_messages_status"),
    )
    op.create_index("ix_api_messages_account_id", "api_messages", ["account_id"])
    op.create_index("ix_api_messages_created_at", "api_messages", ["created_at"])
    op.create_index("ix_api_messages_account_created", "api_messages", ["account_id", "created_at"])
    op.create_index("uq_api_messages_idempotency", "api_messages", ["account_id", "idempotency_key"], unique=True,
                    postgresql_where=sa.text("idempotency_key IS NOT NULL"))

    for table in ("api_keys", "api_messages"):
        enable_rls(op, table)
        enable_admin_policy(op, table)
    op.execute(API_KEY_LOOKUP_SQL)


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS api_key_account(text)")
    op.drop_table("api_messages")
    from app.db.rls import disable_admin_policy, disable_rls
    disable_admin_policy(op, "api_keys")
    disable_rls(op, "api_keys")
    op.drop_column("api_keys", "created_by")
    op.drop_column("api_keys", "domain_id")
    op.drop_column("plans", "api_emails_per_day")
