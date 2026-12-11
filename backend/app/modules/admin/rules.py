"""Pure rules for admin actions, kept free of the database so they are easy to test."""

from datetime import datetime, timedelta

from app.modules.billing.periods import add_months

SETTING_SHOW_PRICES = "show_prices"   # bool: show plan prices on the public website


def restored_status(latest_subscription_status: str | None, paid_until: datetime | None, now: datetime) -> str:
    """The status an account returns to when an admin lifts a suspension."""
    if paid_until is None or paid_until <= now:
        return "past_due"
    return "trial" if latest_subscription_status == "trialing" else "active"


def granted_period(now: datetime, current_end: datetime | None, months: int, days: int) -> tuple[datetime, datetime]:
    """Time added by hand starts where the paid time ends, like a payment, so nothing is lost."""
    start = current_end if current_end and current_end > now else now
    return start, add_months(start, months) + timedelta(days=days)


def granted_status(current: str) -> str:
    """Adding time reactivates a lapsed account but never lifts a suspension."""
    return current if current == "suspended" else "active"
