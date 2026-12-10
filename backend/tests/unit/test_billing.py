import hashlib
import hmac
from datetime import UTC, datetime

import httpx
import pytest

from app.modules.billing import paystack
from app.modules.billing.periods import add_months, next_period, standing

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


def test_add_months_clamps_to_month_end():
    assert add_months(datetime(2026, 1, 31, tzinfo=UTC), 1) == datetime(2026, 2, 28, tzinfo=UTC)
    assert add_months(datetime(2026, 11, 15, tzinfo=UTC), 3) == datetime(2027, 2, 15, tzinfo=UTC)
    assert add_months(NOW, 12) == datetime(2027, 12, 10, 12, 0, tzinfo=UTC)


def test_paying_early_keeps_the_remaining_days():
    trial_end = datetime(2026, 12, 17, tzinfo=UTC)
    assert next_period(NOW, trial_end, 1) == (trial_end, datetime(2027, 1, 17, tzinfo=UTC))


def test_paying_after_lapse_starts_now():
    lapsed = datetime(2026, 11, 1, tzinfo=UTC)
    assert next_period(NOW, lapsed, 1) == (NOW, datetime(2027, 1, 10, 12, 0, tzinfo=UTC))
    assert next_period(NOW, None, 2)[0] == NOW


def test_standing():
    past, future = datetime(2026, 12, 1, tzinfo=UTC), datetime(2026, 12, 20, tzinfo=UTC)
    assert standing("trial", past, NOW) == "past_due"
    assert standing("active", past, NOW) == "past_due"
    assert standing("active", future, NOW) == "active"
    assert standing("past_due", future, NOW) == "past_due"
    assert standing("trial", None, NOW) == "trial"


def test_webhook_signature():
    body = b'{"event":"charge.success","data":{"reference":"km_1"}}'
    sig = hmac.new(b"sk_test_x", body, hashlib.sha512).hexdigest()
    assert paystack.signature_ok(body, sig, "sk_test_x")
    assert not paystack.signature_ok(body + b" ", sig, "sk_test_x")
    assert not paystack.signature_ok(body, None, "sk_test_x")
    assert not paystack.signature_ok(body, sig, "")


def _client(handler) -> httpx.Client:
    return httpx.Client(base_url="https://api.paystack.co", transport=httpx.MockTransport(handler))


def test_initialize_sends_kenyan_channels_and_returns_the_link():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(__import__("json").loads(req.content))
        return httpx.Response(200, json={"status": True, "data": {"authorization_url": "https://checkout.paystack.com/abc"}})

    url = paystack.Paystack("sk_test_x", _client(handler)).initialize(
        email="a@b.co", amount_cents=100000, currency="KES", reference="km_1", callback_url="https://app/billing/return",
        metadata={"plan": "starter"})
    assert url == "https://checkout.paystack.com/abc"
    assert seen["channels"] == ["card", "mobile_money"] and seen["currency"] == "KES" and seen["amount"] == 100000


def test_verify_and_errors():
    def ok(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/transaction/verify/km_1"
        return httpx.Response(200, json={"status": True, "data": {"reference": "km_1", "status": "success",
                                                                  "amount": 100000, "currency": "KES",
                                                                  "channel": "mobile_money"}})
    v = paystack.Paystack("sk_test_x", _client(ok)).verify("km_1")
    assert (v.status, v.amount_cents, v.channel) == ("success", 100000, "mobile_money")

    def bad(req: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"status": False, "message": "Invalid key"})
    with pytest.raises(paystack.PaystackError, match="Invalid key"):
        paystack.Paystack("sk_test_x", _client(bad)).verify("km_1")
    with pytest.raises(paystack.PaystackError, match="not set up"):
        paystack.Paystack("")


def test_billing_emails():
    from app.modules.notifications import templates
    text, _ = templates.render(templates.payment_received("Enock M", "Starter", 3, 300000, "KES",
                                                          datetime(2027, 3, 17, tzinfo=UTC), "km_1", "https://a/billing"))
    assert "KES 3,000" in text and "17 Mar 2027" in text and "km_1" in text
    text, _ = templates.render(templates.renewal_reminder(None, datetime(2026, 12, 17, tzinfo=UTC), "https://a"))
    assert "17 Dec 2026" in text and "M-Pesa" in text
    text, _ = templates.render(templates.subscription_ended("Enock M", "https://a"))
    assert "still" in text and "Renew" in text
