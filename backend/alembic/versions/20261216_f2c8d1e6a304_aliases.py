"""Aliases: addresses on a customer's domain that forward to mailboxes or other addresses.

Revision ID: f2c8d1e6a304
Revises: e4a9c7b2d018
Create Date: 2026-12-16
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.db.rls import enable_admin_policy, enable_rls

revision = "f2c8d1e6a304"
down_revision = "e4a9c7b2d018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "aliases",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("accounts.id", ondelete="RESTRICT",
                                                          name="fk_aliases_account_id_accounts"), nullable=False),
        sa.Column("domain_id", sa.Uuid(), sa.ForeignKey("domains.id", ondelete="RESTRICT",
                                                         name="fk_aliases_domain_id_domains"), nullable=False),
        sa.Column("mail_server_id", sa.Uuid(), sa.ForeignKey("mail_servers.id", ondelete="RESTRICT",
                                                              name="fk_aliases_mail_server_id_mail_servers"),
                  nullable=False),
        sa.Column("local_part", postgresql.CITEXT(), nullable=False),
        sa.Column("address", postgresql.CITEXT(), nullable=False),
        sa.Column("destinations", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("description", sa.String(200)),
        sa.Column("status", sa.String(16), nullable=False, server_default="provisioning"),
        sa.Column("engine_ref", sa.String(255)),
        sa.Column("error", sa.Text()),
        sa.Column("created_by", sa.Uuid()),
        sa.Column("synced_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("address", name=op.f("uq_aliases_address")),
        sa.UniqueConstraint("domain_id", "local_part", name=op.f("uq_aliases_domain_local")),
        sa.CheckConstraint("status in ('provisioning','active','error','deleting')", name=op.f("ck_aliases_status")),
    )
    op.create_index("ix_aliases_account_id", "aliases", ["account_id"])
    op.create_index("ix_aliases_domain_id", "aliases", ["domain_id"])
    op.create_index("ix_aliases_account_status", "aliases", ["account_id", "status"])
    enable_rls(op, "aliases")
    enable_admin_policy(op, "aliases")


def downgrade() -> None:
    op.drop_table("aliases")
