from datetime import UTC, datetime

from app.modules.admin.rules import granted_period, granted_status, restored_status
from app.modules.admin.schemas import AddTimeIn

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def test_restore_goes_back_to_what_was_paid():
    future, past = datetime(2027, 1, 5, tzinfo=UTC), datetime(2026, 12, 1, tzinfo=UTC)
    assert restored_status("active", future, NOW) == "active"
    assert restored_status("trialing", future, NOW) == "trial"
    assert restored_status("active", past, NOW) == "past_due"
    assert restored_status(None, None, NOW) == "past_due"


def test_added_time_starts_after_paid_time():
    end = datetime(2026, 12, 17, tzinfo=UTC)
    assert granted_period(NOW, end, 1, 0) == (end, datetime(2027, 1, 17, tzinfo=UTC))
    assert granted_period(NOW, end, 0, 7) == (end, datetime(2026, 12, 24, tzinfo=UTC))
    assert granted_period(NOW, None, 0, 3) == (NOW, datetime(2026, 12, 14, 12, 0, tzinfo=UTC))


def test_paying_never_lifts_a_suspension():
    assert granted_status("suspended") == "suspended"
    assert granted_status("past_due") == "active"
    assert granted_status("trial") == "active"


def test_add_time_needs_some_time():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        AddTimeIn(plan_code="starter")
    assert AddTimeIn(plan_code="starter", days=5).channel == "bank"
    with pytest.raises(ValidationError):
        AddTimeIn(plan_code="starter", months=1, channel="bitcoin")
