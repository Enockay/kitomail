"""dns connections: any provider in the catalog (cPanel and more), checked in the app

Revision ID: f1a6c3d8e207
Revises: e4b9d2a7c815
Create Date: 2026-12-11 18:00:00
"""
from collections.abc import Sequence

from alembic import op

revision: str = "f1a6c3d8e207"
down_revision: str | None = "e4b9d2a7c815"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE dns_connections DROP CONSTRAINT IF EXISTS ck_dns_connections_provider")


def downgrade() -> None:
    op.execute("ALTER TABLE dns_connections ADD CONSTRAINT ck_dns_connections_provider "
               "CHECK (provider in ('spaceship','cloudflare')) NOT VALID")
