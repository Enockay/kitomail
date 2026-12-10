"""allow the postfix mail engine

Revision ID: 4b7e2c91d0aa
Revises: 9cf40a75999b
Create Date: 2026-12-10 16:00:00
"""
from collections.abc import Sequence

from alembic import op

revision: str = "4b7e2c91d0aa"
down_revision: str | None = "9cf40a75999b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE mail_servers DROP CONSTRAINT ck_mail_servers_engine_kind")
    op.execute("ALTER TABLE mail_servers ADD CONSTRAINT ck_mail_servers_engine_kind "
               "CHECK (engine_kind in ('fake','postfix','stalwart','mailcow'))")


def downgrade() -> None:
    op.execute("ALTER TABLE mail_servers DROP CONSTRAINT ck_mail_servers_engine_kind")
    op.execute("ALTER TABLE mail_servers ADD CONSTRAINT ck_mail_servers_engine_kind "
               "CHECK (engine_kind in ('fake','stalwart','mailcow'))")
