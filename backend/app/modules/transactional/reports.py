"""Delivery reports for API mail: the bounce address each message is sent with, and reading what comes back.

Every API message goes out with the envelope sender b+<message id>.<signature>@<bounce domain>, and asks the
mail server for delivery status notifications (RFC 3461). Our Postfix then reports "relayed" once the
recipient's server accepts the message, and receiving servers report failures. Both come back to that address,
and so do spam complaints (RFC 5965 feedback reports) from providers we are enrolled with.
"""

import hashlib
import hmac
import re
import uuid
from dataclasses import dataclass
from email import message_from_bytes, policy
from email.message import Message

from app.config import settings

# Enhanced status codes that mean the address itself does not work, so mailing it again only hurts.
# 5.1.x bad mailbox or domain, 5.2.1 mailbox disabled, 5.4.1/5.4.4 no such recipient or domain route.
HARD = re.compile(r"^5\.(1\.\d+|2\.1|4\.1|4\.4)$")
_VERP = re.compile(r"^b\+([0-9a-f]{32})\.([0-9a-f]{12})$")
_STATUS = re.compile(r"\b([245]\.\d{1,3}\.\d{1,3})\b")
_UUID = re.compile(r"[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}", re.I)

ACTIONS = {"delivered": "delivered", "relayed": "delivered", "expanded": "delivered",
           "failed": "bounced", "delayed": "deferred"}


def _sign(message_id: uuid.UUID) -> str:
    return hmac.new(settings.secret_key.encode(), b"verp:" + message_id.hex.encode(), hashlib.sha256).hexdigest()[:12]


def bounce_address(message_id: uuid.UUID) -> str:
    return f"b+{message_id.hex}.{_sign(message_id)}@{settings.bounce_domain}"


def message_for(address: str) -> uuid.UUID | None:
    """b+<id>.<sig>@bounces... -> the message id, if the signature is ours. Anything else -> None."""
    local, _, domain = address.strip().strip("<>").lower().rpartition("@")
    m = _VERP.match(local)
    if domain != settings.bounce_domain or not m:
        return None
    message_id = uuid.UUID(m.group(1))
    return message_id if hmac.compare_digest(m.group(2), _sign(message_id)) else None


@dataclass(frozen=True)
class Report:
    type: str                       # delivered | bounced | deferred | complained
    recipient: str | None           # None when a complaint does not say who complained
    status_code: str | None = None  # enhanced status, like 5.1.1
    detail: str | None = None
    message_ref: uuid.UUID | None = None   # from the envelope id or the returned Message-ID

    @property
    def hard(self) -> bool:
        return self.type == "bounced" and bool(self.status_code and HARD.match(self.status_code))


def _address(field: str | None) -> str | None:
    """'rfc822; Jane@Example.com' -> 'jane@example.com'."""
    if not field:
        return None
    value = str(field).split(";", 1)[-1].strip().strip("<>").strip()
    return value.lower() if "@" in value else None


def _ref(text: str | None) -> uuid.UUID | None:
    m = _UUID.search(text or "")
    return uuid.UUID(m.group(0)) if m else None


def _original_message_id(msg: Message) -> uuid.UUID | None:
    for part in msg.walk():
        ctype = part.get_content_type()
        if ctype == "message/rfc822":
            inner = part.get_payload()
            inner = inner[0] if isinstance(inner, list) and inner else inner
            if isinstance(inner, Message):
                return _ref(inner.get("Message-ID"))
        if ctype == "text/rfc822-headers":
            headers = message_from_bytes(_bytes(part), policy=policy.compat32)
            return _ref(headers.get("Message-ID"))
    return None


def _bytes(part: Message) -> bytes:
    data = part.get_payload(decode=True)
    return data if isinstance(data, bytes) else b""


def _blocks(part: Message) -> list[Message]:
    payload = part.get_payload()
    if isinstance(payload, list):
        return [p for p in payload if isinstance(p, Message)]
    # Some servers send the status as text: parse its blank-line separated blocks ourselves.
    text = _bytes(part)
    return [message_from_bytes(b.strip() + b"\n", policy=policy.compat32)
            for b in re.split(rb"\r?\n\r?\n", text) if b.strip()]


def parse(raw: bytes) -> list[Report]:
    """Reads a delivery status notification or a spam complaint. Anything else gives no reports."""
    msg = message_from_bytes(raw, policy=policy.compat32)
    if msg.get_content_type() != "multipart/report":
        return []
    kind = str(msg.get_param("report-type") or "").lower()
    original = _original_message_id(msg)
    reports: list[Report] = []
    for part in msg.walk():
        ctype = part.get_content_type()
        if kind == "delivery-status" and ctype in ("message/delivery-status", "message/global-delivery-status"):
            blocks = _blocks(part)
            if not blocks:
                continue
            envelope_ref = _ref(blocks[0].get("Original-Envelope-Id"))
            for b in blocks[1:]:
                action = (b.get("Action") or "").strip().lower()
                if action not in ACTIONS:
                    continue
                status = _STATUS.search(b.get("Status") or "")
                diagnostic = " ".join(str(b.get("Diagnostic-Code") or "").split()) or None
                if diagnostic and ";" in diagnostic:
                    diagnostic = diagnostic.split(";", 1)[1].strip()
                reports.append(Report(
                    ACTIONS[action], _address(b.get("Original-Recipient")) or _address(b.get("Final-Recipient")),
                    status.group(1) if status else None, (diagnostic or "")[:1000] or None,
                    envelope_ref or original))
        elif kind == "feedback-report" and ctype == "message/feedback-report":
            blocks = _blocks(part)
            fields = blocks[0] if blocks else Message()
            if (fields.get("Feedback-Type") or "abuse").strip().lower() in ("abuse", "fraud", "virus"):
                reports.append(Report("complained", _address(fields.get("Original-Rcpt-To")), None,
                                      "The recipient marked this email as spam.", original))
    return reports
