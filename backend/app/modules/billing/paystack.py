"""Paystack: hosted checkout (cards, M-Pesa, Airtel Money) and payment verification.

Flow: initialize() returns Paystack's checkout URL; the customer pays there and comes back to callback_url
with ?reference=. Paystack also sends a signed charge.success webhook. Either way the worker calls verify()
and only trusts what Paystack's API says, never the browser or the webhook body alone.
"""

import hashlib
import hmac
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import settings

# Kenya: card covers Visa and Mastercard; mobile_money covers M-Pesa and Airtel Money.
CHANNELS = ["card", "mobile_money"]


class PaystackError(Exception):
    pass


@dataclass(frozen=True)
class Verified:
    reference: str
    status: str          # success, failed, abandoned, ongoing, pending ...
    amount_cents: int
    currency: str
    channel: str | None
    paid_at: str | None
    gateway_response: str | None


class Paystack:
    def __init__(self, secret_key: str | None = None, client: httpx.Client | None = None) -> None:
        key = secret_key if secret_key is not None else settings.paystack_secret_key
        if not key:
            raise PaystackError("Payments are not set up yet. Add PAYSTACK_SECRET_KEY.")
        self.c = client or httpx.Client(base_url=settings.paystack_base_url, timeout=20,
                                        headers={"Authorization": f"Bearer {key}"})

    def _data(self, r: httpx.Response) -> dict[str, Any]:
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code >= 400 or not body.get("status"):
            raise PaystackError(body.get("message") or f"Paystack answered {r.status_code}.")
        return body.get("data") or {}

    def initialize(self, *, email: str, amount_cents: int, currency: str, reference: str, callback_url: str,
                   metadata: dict[str, Any]) -> str:
        data = self._data(self.c.post("/transaction/initialize", json={
            "email": email, "amount": amount_cents, "currency": currency, "reference": reference,
            "callback_url": callback_url, "metadata": metadata, "channels": CHANNELS,
        }))
        url = data.get("authorization_url")
        if not url:
            raise PaystackError("Paystack did not return a checkout link.")
        return str(url)

    def verify(self, reference: str) -> Verified:
        d = self._data(self.c.get(f"/transaction/verify/{reference}"))
        return Verified(reference=str(d.get("reference") or reference), status=str(d.get("status") or ""),
                        amount_cents=int(d.get("amount") or 0), currency=str(d.get("currency") or ""),
                        channel=d.get("channel"), paid_at=d.get("paid_at"),
                        gateway_response=d.get("gateway_response"))


def signature_ok(body: bytes, signature: str | None, secret_key: str | None = None) -> bool:
    """Paystack signs the raw webhook body with HMAC-SHA512 of the secret key (x-paystack-signature)."""
    key = secret_key if secret_key is not None else settings.paystack_secret_key
    if not key or not signature:
        return False
    expected = hmac.new(key.encode(), body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature)
