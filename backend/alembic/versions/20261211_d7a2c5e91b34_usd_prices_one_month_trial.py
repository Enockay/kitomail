"""USD list prices, new domain limits, and a one month trial

Starter $3 / 5 domains, Business $8 / 10 domains, Reseller $15 / 100 domains. KES is what Paystack charges
(M-Pesa and Airtel Money only take shillings), at about 130 KES to the dollar. Trials still running are
stretched to one month from when they started. Prices are shown on the website.

Revision ID: d7a2c5e91b34
Revises: c3e8b14f2a60
Create Date: 2026-12-11 14:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d7a2c5e91b34"
down_revision: str | None = "c3e8b14f2a60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW = {"starter": (300, 39000, 5), "business": (800, 104000, 10), "reseller": (1500, 195000, 100)}
OLD = {"starter": (0, 100000, 1), "business": (0, 300000, 5), "reseller": (0, 1000000, 25)}


def _set(values: dict[str, tuple[int, int, int]]) -> None:
    for code, (usd, kes, domains) in values.items():
        op.execute(sa.text("UPDATE plans SET price_usd_cents = :u, price_kes_cents = :k, max_domains = :d, "
                           "updated_at = now() WHERE code = :c").bindparams(u=usd, k=kes, d=domains, c=code))


def upgrade() -> None:
    _set(NEW)
    # subscriptions is under forced RLS; the platform_admin policy lets this one transaction see every row.
    op.execute("SELECT set_config('app.platform_admin', 'on', true)")
    op.execute("UPDATE subscriptions SET period_end = period_start + interval '1 month', updated_at = now() "
               "WHERE status = 'trialing' AND period_end > now() "
               "AND period_end < period_start + interval '1 month'")
    # These are the real prices, so show them on the website (switch in admin > Plans and prices).
    op.execute("INSERT INTO settings (key, value) VALUES ('show_prices', 'true'::jsonb) "
               "ON CONFLICT (key) DO UPDATE SET value = 'true'::jsonb, updated_at = now()")
    op.execute("UPDATE accounts SET trial_ends_at = s.period_end FROM subscriptions s "
               "WHERE s.account_id = accounts.id AND s.status = 'trialing' AND accounts.status = 'trial'")


def downgrade() -> None:
    _set(OLD)
    op.execute("DELETE FROM settings WHERE key = 'show_prices'")
