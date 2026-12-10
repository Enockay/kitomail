"""Outbound sending limits: the rules, kept free of I/O so they are easy to test.

Postfix asks the policy server (policy_server.py) about every recipient of mail sent by a signed-in mailbox.
- Over the plan's daily limit: try again later (450). Phones keep the message and retry; nothing is paused.
- Over the hourly limit (half the daily one, at least 100): this looks like a stolen password, so sending is paused
  until the owner resumes it. Receiving keeps working.
- A mailbox may only send as an address on its own domain.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

DEFAULT_DAILY = 20   # an account without a plan gets the trial's limit
# Below this the daily limit is the brake: a small plan never pauses, it just waits for tomorrow.
MIN_HOURLY = 100


@dataclass(frozen=True)
class Sender:
    mailbox_id: uuid.UUID
    account_id: uuid.UUID
    address: str
    daily_limit: int
    paused: bool = False
    account_ok: bool = True   # trial or paid; past_due accounts receive but do not send

    @property
    def hourly_limit(self) -> int:
        return hourly_limit(self.daily_limit)


def hourly_limit(daily: int) -> int:
    return max(daily // 2, MIN_HOURLY)


def domain_of(address: str) -> str:
    return address.rpartition("@")[2].lower()


def may_send_as(login: str, envelope_from: str) -> bool:
    """Bounces have an empty sender; anything else must be on the login's own domain."""
    return not envelope_from or domain_of(envelope_from) == domain_of(login)


def window_keys(mailbox_id: uuid.UUID, now: datetime) -> tuple[str, str]:
    return f"send:{mailbox_id}:h:{now:%Y%m%d%H}", f"send:{mailbox_id}:d:{now:%Y%m%d}"


def paused_key(mailbox_id: uuid.UUID) -> str:
    return f"send:paused:{mailbox_id}"


# Postfix actions. The text is what the person sees in the bounce or in their mail app.
PAUSED = ("550 5.7.1 Sending from this mailbox is paused because it sent an unusual amount of mail. "
          "The account owner can resume it in KitoMail.")
NOT_YOURS = "553 5.7.1 You can only send as an address on your own domain."
NOT_PAID = ("550 5.7.1 Sending is off because this domain's KitoMail plan has ended. "
            "The account owner can renew it in KitoMail; incoming mail still arrives.")


def over_daily(limit: int) -> str:
    return f"450 4.7.1 This mailbox reached its limit of {limit} recipients today. Try again tomorrow."


@dataclass(frozen=True)
class Decision:
    action: str             # DUNNO lets Postfix carry on with its other checks
    count: bool = False     # keep this recipient in the counters
    pause: bool = False     # pause the mailbox now


def decide(sender: Sender, login: str, envelope_from: str, hour_count: int, day_count: int) -> Decision:
    """hour_count and day_count already include this recipient."""
    if not may_send_as(login, envelope_from):
        return Decision(NOT_YOURS)
    if not sender.account_ok:
        return Decision(NOT_PAID)
    if sender.paused:
        return Decision(PAUSED)
    if day_count > sender.daily_limit:
        return Decision(over_daily(sender.daily_limit))
    if hour_count > sender.hourly_limit:
        return Decision(PAUSED, pause=True)
    return Decision("DUNNO", count=True)
