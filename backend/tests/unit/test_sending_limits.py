import io
import uuid

import pytest

from app.modules.abuse import limits, policy_server
from app.modules.abuse.limits import NOT_YOURS, PAUSED, Sender, decide, hourly_limit, may_send_as

BOX = Sender(uuid.uuid4(), uuid.uuid4(), "sales@acme.co.ke", daily_limit=200)


def test_hourly_limit_is_half_the_daily_one_with_a_floor():
    assert hourly_limit(200) == 100
    assert hourly_limit(500) == 250
    assert hourly_limit(20) == 100   # trial: the daily limit of 20 stops it first, so it never pauses


def test_may_send_as_own_domain_or_bounce_only():
    assert may_send_as("sales@acme.co.ke", "sales@acme.co.ke")
    assert may_send_as("sales@acme.co.ke", "info@ACME.co.ke")
    assert may_send_as("sales@acme.co.ke", "")
    assert not may_send_as("sales@acme.co.ke", "ceo@bank.com")


def test_decide():
    ok = decide(BOX, BOX.address, BOX.address, hour_count=1, day_count=1)
    assert ok.action == "DUNNO" and ok.count and not ok.pause
    assert decide(BOX, BOX.address, "x@other.com", 1, 1).action == NOT_YOURS
    daily = decide(BOX, BOX.address, BOX.address, hour_count=5, day_count=201)
    assert daily.action.startswith("450 ") and "200" in daily.action and not daily.pause and not daily.count
    burst = decide(BOX, BOX.address, BOX.address, hour_count=101, day_count=101)
    assert burst.action == PAUSED and burst.pause and not burst.count
    paused = Sender(BOX.mailbox_id, BOX.account_id, BOX.address, 200, paused=True)
    assert decide(paused, BOX.address, BOX.address, 1, 1) == limits.Decision(PAUSED)


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, int] = {}

    def incr(self, k: str) -> int:
        self.data[k] = self.data.get(k, 0) + 1
        return self.data[k]

    def decr(self, k: str) -> int:
        self.data[k] = self.data.get(k, 0) - 1
        return self.data[k]

    def expire(self, k: str, s: int) -> bool:
        return True

    def set(self, k: str, v: str) -> bool:
        self.data[k] = 1
        return True

    def exists(self, k: str) -> int:
        return int(k in self.data)

    def pipeline(self) -> "FakePipe":
        return FakePipe(self)


class FakePipe:
    def __init__(self, r: FakeRedis) -> None:
        self.r, self.calls = r, []

    def __getattr__(self, name):
        def call(*a):
            self.calls.append((name, a))
            return self
        return call

    def execute(self) -> list:
        return [getattr(self.r, n)(*a) for n, a in self.calls]


@pytest.fixture
def policy(monkeypatch):
    small = Sender(uuid.uuid4(), uuid.uuid4(), "sales@acme.co.ke", daily_limit=20)
    fake, paused = FakeRedis(), []
    monkeypatch.setattr(policy_server, "_redis", fake)
    monkeypatch.setattr(policy_server, "lookup", lambda login: small if login == small.address else None)
    def pause(s, n):
        paused.append(n)
        fake.set(limits.paused_key(s.mailbox_id), "1")
    monkeypatch.setattr(policy_server, "pause", pause)
    return small, fake, paused


def req(login: str = "sales@acme.co.ke", sender: str = "sales@acme.co.ke", state: str = "RCPT") -> dict[str, str]:
    return {"request": "smtpd_access_policy", "protocol_state": state, "sasl_username": login,
            "sender": sender, "recipient": "someone@gmail.com"}


def test_mail_from_outside_and_unmanaged_logins_pass(policy):
    assert policy_server.evaluate(req(login="")) == "DUNNO"
    assert policy_server.evaluate(req(login="no-reply@kitomailer.com", sender="no-reply@kitomailer.com")) == "DUNNO"
    assert policy_server.evaluate(req(state="DATA")) == "DUNNO"


def test_daily_limit_defers_and_does_not_count_refusals(policy):
    box, fake, paused = policy
    hour_key, day_key = limits.window_keys(box.mailbox_id, policy_server.datetime.now(policy_server.UTC))
    # Trial: daily limit 20 is far below the hourly floor of 100, so it waits for tomorrow and never pauses.
    results = [policy_server.evaluate(req()) for _ in range(22)]
    assert results[:20] == ["DUNNO"] * 20
    assert all(r.startswith("450 ") for r in results[20:])
    assert fake.data[day_key] == 20 and not paused


def test_burst_pauses_then_everything_is_refused(policy, monkeypatch):
    box, fake, paused = policy
    big = Sender(box.mailbox_id, box.account_id, box.address, daily_limit=500)   # hourly 250
    monkeypatch.setattr(policy_server, "lookup", lambda login: big)
    results = [policy_server.evaluate(req()) for _ in range(253)]
    assert results[:250] == ["DUNNO"] * 250
    assert results[250] == PAUSED and paused == [251]
    assert results[251:] == [PAUSED, PAUSED]


def test_spoofed_sender_is_refused(policy):
    assert policy_server.evaluate(req(sender="boss@bank.com")) == NOT_YOURS


def test_handler_speaks_postfix_protocol(monkeypatch):
    monkeypatch.setattr(policy_server, "evaluate", lambda a: "DUNNO" if a.get("sasl_username") == "" else "450 4.7.1 x")
    body = b"request=smtpd_access_policy\nsasl_username=\n\nrequest=smtpd_access_policy\nsasl_username=a@b.c\n\n"
    out = io.BytesIO()
    handler = policy_server.Handler.__new__(policy_server.Handler)
    handler.rfile, handler.wfile = io.BytesIO(body), out
    handler.handle()
    assert out.getvalue() == b"action=DUNNO\n\naction=450 4.7.1 x\n\n"


def test_handler_lets_mail_through_on_errors(monkeypatch):
    def boom(_):
        raise RuntimeError("database down")
    monkeypatch.setattr(policy_server, "evaluate", boom)
    out = io.BytesIO()
    handler = policy_server.Handler.__new__(policy_server.Handler)
    handler.rfile, handler.wfile = io.BytesIO(b"request=smtpd_access_policy\n\n"), out
    handler.handle()
    assert out.getvalue() == b"action=DUNNO\n\n"


def test_sending_paused_email():
    from app.modules.notifications import templates
    text, html = templates.render(templates.sending_paused("Amina W", "sales@acme.co.ke", "Sent to 101 recipients.",
                                                           "https://app/x"))
    assert "Hi Amina" in text and "Resume sending" in text and "sales@acme.co.ke" in html


def test_unpaid_account_cannot_send():
    from dataclasses import replace
    lapsed = replace(BOX, account_ok=False)
    assert decide(lapsed, BOX.address, BOX.address, 1, 1).action == limits.NOT_PAID
    # spoofing is still reported as spoofing
    assert decide(lapsed, BOX.address, "x@bank.com", 1, 1).action == NOT_YOURS
