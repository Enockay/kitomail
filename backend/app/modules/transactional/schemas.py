"""Shapes for the public Email API (documented at kitomailer.com/docs) and the dashboard pages behind it."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import ips, templating
from .models import WEBHOOK_EVENTS

MAX_RECIPIENTS = 50
MAX_ATTACHMENTS = 10
MAX_TOTAL_BYTES = 10 * 1024 * 1024
MAX_TAGS = 10
MAX_VARIABLES = 100
MAX_TEMPLATE_BYTES = 512 * 1024
MAX_SCHEDULE_HOURS = 72

Variables = dict[str, str | int | float | bool | None]


def _check_variables(v: Variables) -> Variables:
    if len(v) > MAX_VARIABLES:
        raise ValueError(f"At most {MAX_VARIABLES} variables.")
    for k, val in v.items():
        if not templating.PLACEHOLDER.fullmatch("{{" + k + "}}"):
            raise ValueError(f"{k!r} is not a valid variable name: use letters, digits and _.")
        if isinstance(val, str) and len(val) > 10_000:
            raise ValueError(f"{k}: at most 10,000 characters.")
    return v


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
    subject: str | None = Field(None, min_length=1, max_length=998,
                                description="Required unless you send with a template.")
    html: str | None = Field(None, description="HTML body. Send html, text or both.")
    text: str | None = Field(None, description="Plain text body. Recommended alongside html.")
    headers: dict[str, str] = Field(default_factory=dict,
                                    description="Extra headers, e.g. {\"X-Order-Id\": \"1042\"}.")
    attachments: list[Attachment] = Field(default_factory=list, max_length=MAX_ATTACHMENTS,
                                          description="Up to 10 files, 10 MB in total with the body.")
    tags: list[str] = Field(default_factory=list, max_length=MAX_TAGS,
                            description="Labels to find messages in your logs, e.g. [\"password-reset\"].")
    template: str | None = Field(None, max_length=80, description=(
        "Name of one of your templates. Its subject and body are used, so leave subject, html and text out."))
    variables: Variables = Field(default_factory=dict, description=(
        'Values for the template\'s placeholders, e.g. {"first_name": "Jane", "order_id": 1042}.'))
    send_at: datetime | None = Field(None, description=(
        "When to send, up to 72 hours ahead, as ISO 8601 with a time zone, e.g. 2026-12-24T08:00:00+03:00. "
        "Leave out to send now. A scheduled email can be canceled until it goes."))

    _lists = field_validator("to", "cc", "bcc", "tags", mode="before")(_as_list)
    _vars = field_validator("variables")(_check_variables)


class EmailAccepted(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "id": "0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a", "status": "queued"}})

    id: uuid.UUID = Field(description="Use it to look the message up later.")
    status: str = Field(description="queued, or scheduled when you sent send_at.")
    scheduled_at: datetime | None = None
    suppressed: list[str] = Field(default_factory=list, description=(
        "Recipients left out because they are on your suppression list (they bounced or complained before)."))


class EmailOut(BaseModel):
    """A message as it appears in your logs."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str = Field(description="scheduled: waiting for its send_at. "
                                    "queued: accepted, waiting to be handed to the mail server. "
                                    "sent: our mail server has it and is delivering it. failed: could not be sent. "
                                    "What happened to each recipient after that is in delivered, bounced, "
                                    "complained and the email's events. canceled: a scheduled email you canceled.")
    from_email: str
    from_name: str | None
    to: list[str]
    cc: list[str]
    bcc: list[str]
    reply_to: str | None
    subject: str
    tags: list[str]
    template: str | None = Field(None, description="The template it was sent with.")
    scheduled_at: datetime | None = Field(None, description="When it is (or was) due to go, if scheduled.")
    recipients: int
    size_bytes: int
    error: str | None
    created_at: datetime
    sent_at: datetime | None
    delivered: int = Field(0, description="Recipients whose mail server accepted the email.")
    bounced: int = Field(0, description="Recipients whose mail server refused it.")
    complained: int = Field(0, description="Recipients who marked it as spam.")
    suppressed: list[str] = Field(default_factory=list, description="Recipients left out: on your suppression list.")
    api_key_id: uuid.UUID | None = None


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recipient: str
    type: str = Field(description="delivered, bounced, deferred (still trying), complained or suppressed.")
    status_code: str | None = Field(None, description="The receiving server's status, like 5.1.1.")
    detail: str | None = Field(None, description="The receiving server's message.")
    created_at: datetime


class EmailDetail(EmailOut):
    events: list[EventOut] = Field(default_factory=list, description="What happened to each recipient, oldest first.")


class EmailList(BaseModel):
    items: list[EmailOut]
    total: int


def _template_name(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip().lower()
    if not templating.NAME.match(v):
        raise ValueError("Use 1 to 80 lowercase letters, digits, - and _, starting with a letter or digit.")
    return v


class TemplateIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "name": "order-confirmation", "description": "Sent when an order is paid",
        "subject": "Your order #{{ order_id }} is confirmed",
        "html": "<p>Hi {{ first_name | there }},</p><p>Thank you for order #{{ order_id }}.</p>",
        "text": "Hi {{ first_name | there }}, thank you for order #{{ order_id }}."}})

    name: str = Field(description="What you send by: lowercase letters, digits, - and _, e.g. order-confirmation.")
    description: str | None = Field(None, max_length=300)
    subject: str = Field(min_length=1, max_length=998)
    html: str | None = Field(None, max_length=MAX_TEMPLATE_BYTES)
    text: str | None = Field(None, max_length=MAX_TEMPLATE_BYTES)

    _name = field_validator("name")(_template_name)


class TemplatePatch(BaseModel):
    name: str | None = None
    description: str | None = Field(None, max_length=300)
    subject: str | None = Field(None, min_length=1, max_length=998)
    html: str | None = Field(None, max_length=MAX_TEMPLATE_BYTES)
    text: str | None = Field(None, max_length=MAX_TEMPLATE_BYTES)

    _name = field_validator("name")(_template_name)


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    subject: str
    html: str | None
    text: str | None
    variables: list[str] = Field(default_factory=list, description="Placeholders it uses.")
    required: list[str] = Field(default_factory=list, description="Placeholders with no fallback: send these.")
    created_at: datetime
    updated_at: datetime


class TemplatePreviewIn(BaseModel):
    subject: str = Field("", max_length=998)
    html: str | None = Field(None, max_length=MAX_TEMPLATE_BYTES)
    text: str | None = Field(None, max_length=MAX_TEMPLATE_BYTES)
    variables: Variables = Field(default_factory=dict)

    _vars = field_validator("variables")(_check_variables)


class TemplatePreview(BaseModel):
    subject: str
    html: str | None
    text: str | None
    variables: list[str]
    missing: list[str] = Field(description="Required placeholders with no value: sending would be refused.")


class SendingDomain(BaseModel):
    name: str
    status: str
    can_send: bool = Field(description="True when the domain is verified and its DNS is in order.")


class Usage(BaseModel):
    sent_this_month: int = Field(description="Recipients counted this calendar month (UTC).")
    monthly_allowance: int = Field(description="Emails your plan includes each month.")
    included_left: int = Field(description="Included emails left this month.")
    bought_emails: int = Field(description="Bought emails left. They never expire and are used after the month's.")
    resets_at: datetime = Field(description="When the included emails start again: the 1st of next month, UTC.")
    price_per_1000_usd: float = Field(description="What 1,000 more emails cost, in US dollars.")
    min_purchase_usd: int
    max_purchase_usd: int
    paused: bool = Field(False, description="True when we stopped API sending for too many bounces or complaints.")
    paused_reason: str | None = None


class SuppressionIn(BaseModel):
    email: str = Field(max_length=254, examples=["old.customer@example.com"])


class SuppressionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    reason: str = Field(description="bounce, complaint or manual.")
    detail: str | None
    message_id: uuid.UUID | None = Field(None, description="The email that bounced or was reported.")
    created_at: datetime


class SuppressionList(BaseModel):
    items: list[SuppressionOut]
    total: int


def _check_events(v: list[str]) -> list[str]:
    bad = [e for e in v if e not in WEBHOOK_EVENTS]
    if bad:
        raise ValueError(f"Unknown events: {', '.join(bad)}. Use: {', '.join(WEBHOOK_EVENTS)}.")
    return list(dict.fromkeys(v))


class WebhookIn(BaseModel):
    url: str = Field(max_length=500, examples=["https://shop.example.com/hooks/kitomail"])
    events: list[str] = Field(min_length=1, description="Any of: " + ", ".join(WEBHOOK_EVENTS))
    password: str = Field(min_length=1, max_length=256, description="Your KitoMail password, to confirm it is you.")

    @field_validator("events")
    @classmethod
    def _events(cls, v: list[str]) -> list[str]:
        return _check_events(v)


class WebhookPatch(BaseModel):
    url: str | None = Field(None, max_length=500)
    events: list[str] | None = None
    active: bool | None = None
    password: str | None = Field(None, max_length=256, description="Required to change the url.")

    @field_validator("events")
    @classmethod
    def _events(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _check_events(v)


class WebhookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    url: str
    events: list[str]
    active: bool
    created_at: datetime
    last_success_at: datetime | None
    last_error: str | None
    last_error_at: datetime | None
    failures: int


class WebhookCreated(WebhookOut):
    secret: str = Field(description="Check every request's KitoMail-Signature with it. Shown once.")


class WebhookTest(BaseModel):
    ok: bool
    status: int | None = None
    error: str | None = None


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
