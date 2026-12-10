"""Paid periods. Paying buys whole calendar months that start when the current period ends,
so paying early (or during the trial) never loses days."""

import calendar
from datetime import datetime, timedelta

REMIND_BEFORE = timedelta(days=3)
# Accounts that may send mail and add domains and mailboxes. Anything else is waiting for payment.
GOOD_STANDING = ("trial", "active")


def add_months(d: datetime, months: int) -> datetime:
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    return d.replace(year=year, month=month, day=min(d.day, calendar.monthrange(year, month)[1]))


def next_period(now: datetime, current_end: datetime | None, months: int) -> tuple[datetime, datetime]:
    start = current_end if current_end and current_end > now else now
    return start, add_months(start, months)


def standing(status: str, paid_until: datetime | None, now: datetime) -> str:
    """The status an account should have now: trial and active fall to past_due once the period is over."""
    if status in GOOD_STANDING and paid_until is not None and paid_until <= now:
        return "past_due"
    return status
