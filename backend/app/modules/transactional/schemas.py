"""Shapes for the public Email API (documented at kitomailer.com/docs) and the dashboard pages behind it."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import ips

MAX_RECIPIENTS = 50
MAX_ATTACHMENTS = 10
MAX_TOTAL_BYTES = 10 * 1024 * 1024
MAX_TAGS = 10


def _as_list(v: object) -> object:
    if v is None:
        return []
    return [v] if isinstance(v, str) else v


class Attachment(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "filename": "invoice-1042.pdf", "content": "JVBERi0xLjQK...", "content_type": "application/pdf"}})

    filename: str = Field(min_length=1, max_length=255, description="Name the recipient sees.")
    content: str = Field(description="The file, base64 encoded.")
    content_type: str | None = Field(None, max_length=255,
                                     description="MIME type. Worked out from the file name when left out.")


class SendEmail(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "from": "Acme Orders <orders@acme.co.ke>",
        "to": ["jane@example.com"],
        "subject": "Your order #1042 is confirmed",
        "html": "<p>Hi Jane, thank you for your order.</p>",
        "text": "Hi Jane, thank you for your order.",
        "reply_to": "support@acme.co.ke",
        "tags": ["order-confirmation"],
    }}, populate_by_name=True)

    from_: str = Field(alias="from", max_length=320,
                       description='Sender, on one of your verified domains: "orders@acme.co.ke" or '
                                   '"Acme Orders <orders@acme.co.ke>".')
    to: list[str] = Field(description="One address or a list. Up to 50 recipients across to, cc and bcc.")
    cc: list[str] = Field(default_factory=list)
    bcc: list[str] = Field(default_factory=list)
    reply_to: str | None = Field(None, max_length=320, description="Where replies go, if not the sender.")
    subject: str = Field(min_length=1, max_length=998)
    html: str | None = Field(None, description="HTML body. Send html, text or both.")
    text: str | None = Field(None, description="Plain text body. Recommended alongside html.")
    headers: dict[str, str] = Field(default_factory=dict,
                                    description="Extra headers, e.g. {\"X-Order-Id\": \"1042\"}.")
    attachments: list[Attachment] = Field(default_factory=list, max_length=MAX_ATTACHMENTS,
                                          description="Up to 10 files, 10 MB in total with the body.")
    tags: list[str] = Field(default_factory=list, max_length=MAX_TAGS,
                            description="Labels to find messages in your logs, e.g. [\"password-reset\"].")

    _lists = field_validator("to", "cc", "bcc", "tags", mode="before")(_as_list)


class EmailAccepted(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "id": "0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a", "status": "queued"}})

    id: uuid.UUID = Field(description="Use it to look the message up later.")
    status: str


class EmailOut(BaseModel):
    """A message as it appears in your logs."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str = Field(description="queued: accepted, waiting to be handed to the mail server. "
                                    "sent: accepted by our mail server for delivery. failed: could not be sent.")
    from_email: str
    from_name: str | None
    to: list[str]
    cc: list[str]
    bcc: list[str]
    reply_to: str | None
    subject: str
    tags: list[str]
    recipients: int
    size_bytes: int
    error: str | None
    created_at: datetime
    sent_at: datetime | None
    api_key_id: uuid.UUID | None = None


class EmailList(BaseModel):
    items: list[EmailOut]
    total: int


class SendingDomain(BaseModel):
    name: str
    status: str
    can_send: bool = Field(description="True when the domain is verified and its DNS is in order.")


class Usage(BaseModel):
    sent_today: int = Field(description="Recipients counted today (UTC).")
    daily_limit: int = Field(description="Your plan's daily limit.")
    resets_at: datetime


class CallerIp(BaseModel):
    ip: str = Field(examples=["203.0.113.7"])


# ---- Dashboard -----------------------------------------------------------------------------------------

class ApiKeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    domain_id: uuid.UUID | None = Field(None, description="Restrict the key to one domain. Empty: any of yours.")
    allowed_ips: list[str] = Field(description="Addresses or ranges (CIDR) that may use the key. At least one.")
    password: str = Field(min_length=1, max_length=256, description="Your KitoMail password, to confirm it is you.")

    @field_validator("allowed_ips")
    @classmethod
    def _ips(cls, v: list[str]) -> list[str]:
        return ips.normalise(v)


class ApiKeyPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    allowed_ips: list[str] | None = None
    password: str | None = Field(None, max_length=256, description="Required to change allowed_ips.")

    @field_validator("allowed_ips")
    @classmethod
    def _ips(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else ips.normalise(v)


class ApiKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    prefix: str
    domain_id: uuid.UUID | None
    allowed_ips: list[str]
    created_at: datetime
    last_used_at: datetime | None
    last_used_ip: str | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    key: str = Field(description="Shown once. Store it in your app's secrets; it cannot be retrieved later.")
