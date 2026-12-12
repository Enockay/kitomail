from datetime import UTC, datetime

from app.modules.transactional.pricing import Pricing
from app.modules.transactional.service import month_start, next_month


def test_about_a_thousand_emails_a_dollar():
    p = Pricing(1.0)
    assert p.emails_for(1) == 1000
    assert p.emails_for(10) == 10_000
    assert p.emails_for(1.37) == 1370
    assert Pricing(1.3).emails_for(1) == 769   # rounded down, never a part email


def test_price_change_scales():
    assert Pricing(0.8).emails_for(2) == 2500
    assert Pricing(1.25).emails_for(12.5) == 10_000


def test_months():
    assert month_start(datetime(2026, 12, 18, 15, tzinfo=UTC)) == datetime(2026, 12, 1, tzinfo=UTC)
    assert next_month(datetime(2026, 12, 1, tzinfo=UTC)) == datetime(2027, 1, 1, tzinfo=UTC)
    assert next_month(datetime(2027, 1, 1, tzinfo=UTC)) == datetime(2027, 2, 1, tzinfo=UTC)
    assert next_month(datetime(2028, 2, 1, tzinfo=UTC)) == datetime(2028, 3, 1, tzinfo=UTC)
