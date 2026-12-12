"""The public Email API at https://api.kitomailer.com/v1, with its own OpenAPI document (the published docs).

Mounted on the main app at /v1. Authentication is an API key, not a user session.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Header, Query, Request, status

from app.core.deps import DB
from app.core.errors import install_handlers

from . import ips, service
from .router import email_detail
from .schemas import (
    CallerIp,
    EmailAccepted,
    EmailDetail,
    EmailList,
    EmailOut,
    SendEmail,
    SendingDomain,
    SuppressionIn,
    SuppressionList,
    SuppressionOut,
    TemplateIn,
    TemplateOut,
    TemplatePatch,
    Usage,
)

DESCRIPTION = """
Send email from your own domain with one HTTP request: order confirmations, receipts, one-time codes,
password resets and other messages your app sends to one person at a time.

**Base URL:** `https://api.kitomailer.com/v1`

### Authentication
Create a key under **Email API** in the KitoMail dashboard and send it in every request:

```
Authorization: Bearer km_live_xxxxxxxxxxxxxxxx
```

Keep keys secret: use them only from your server, never in a browser or mobile app.

### Allowed IP addresses
Every key lists the IP addresses (or ranges, such as `203.0.113.0/24`) allowed to use it. Requests from anywhere
else are refused with `403 ip_not_allowed`, so a leaked key is useless to whoever finds it. To see the address your
server calls from, run this on that server:

```
curl https://api.kitomailer.com/v1/ip
```

Then add it to the key under **Email API** in the dashboard. Your server needs a fixed outgoing address; most VPS
and cloud servers have one.

### Sending domains
The `from` address must be on a domain you added to KitoMail and whose DNS setup is complete. SPF and DKIM
are already in place for it, so your mail is signed and trusted by Gmail, Outlook and others.

### Limits
* **Monthly:** your plan includes emails each month (1,000 on the trial); each recipient (to, cc and bcc)
  counts once. The count starts again on the 1st (UTC). When they run out, buy more in the dashboard under
  **Email API** at US$1 per 1,000, paid by card: bought emails never expire and are used only once the
  month's included ones are gone. See `GET /v1/usage`.
* **Rate:** up to 10 requests per second per key.
* **Size:** up to 50 recipients and 10 MB per email, attachments included.

### Templates
Save a subject and body once, under **Email API → Templates** in the dashboard or with `POST /v1/templates`, and
send it by name with values for its placeholders:

```json
{"from": "orders@yourdomain.com", "to": "jane@example.com",
 "template": "order-confirmation", "variables": {"first_name": "Jane", "order_id": 1042}}
```

In the template, `{{ first_name }}` is required (the email is refused with `422 template_variables_missing` if it is
not sent) and `{{ first_name | there }}` falls back to "there". Values are HTML-escaped in the html body.

### Scheduled sending
Add `send_at` (ISO 8601 with a time zone, up to 72 hours ahead) and the email waits, with status `scheduled`, until
then. Cancel it with `POST /v1/emails/{id}/cancel` until it goes. It counts towards the month it is due to go in.

### Delivery tracking
`POST /v1/emails` answers at once with `202` and the email's id; we deliver in the background. Follow what happened
with `GET /v1/emails/{id}`: its `status` says whether our mail server has it, and its `events` say, per recipient,
whether the receiving server accepted it (`delivered`), refused it (`bounced`, with the server's reason), or the
recipient reported it as spam (`complained`). Or receive the same as webhooks, below.

### Suppression list
Addresses that bounce permanently (the mailbox or domain does not exist) or report your email as spam are added
to your suppression list, and later emails skip them: sending to dead addresses is what gets a domain's mail sent
to spam. Skipped recipients are listed in the response's `suppressed`. If every recipient is suppressed the email
is refused with `422 all_recipients_suppressed`. Manage the list with the `/v1/suppressions` endpoints.

If too much of an account's API email bounces (over 10% in 7 days) or is reported as spam, its API sending is paused
(`403 sending_paused`) until we have talked with you. Your mailboxes are not affected.

### Webhooks
Add an HTTPS endpoint under **Email API → Webhooks** in the dashboard and we POST each event to it as JSON:

```json
{"id": "...", "type": "email.bounced", "created_at": "2026-12-12T10:00:00Z",
 "data": {"email_id": "...", "recipient": "jane@example.com", "from": "orders@yourdomain.com",
          "subject": "Order 1042", "tags": ["order"], "status_code": "5.1.1", "detail": "550 5.1.1 No such user"}}
```

Event types: `email.sent`, `email.delivered`, `email.bounced`, `email.complained`, `email.failed`. Every request has a
`KitoMail-Signature: t=<unix time>,v1=<signature>` header, where the signature is the hex HMAC-SHA256 of
`<t>.<raw request body>` with your endpoint's signing secret. Check it, and that `t` is recent, before trusting a
request. Answer with any 2xx quickly; anything else is retried for about 4 hours. The same event can arrive twice:
use `id` to ignore repeats.

### Retries and idempotency
Send an `Idempotency-Key` header (any unique string, such as your order id) and a retried request returns the
original email instead of sending it twice.

### Errors
Every error has the same shape and an HTTP status that tells you what to do:

```json
{"code": "sender_not_allowed", "message": "example.com is not one of your domains...", "details": {}}
```

| Status | Meaning |
|---|---|
| 400 / 422 | The request is not valid. Fix it before retrying. |
| 401 | Missing, wrong or revoked API key. |
| 403 | This IP address, sender, domain or account may not send right now. |
| 402 | `email_limit_reached`: this month's emails and your bought emails are used up. Buy more in the dashboard. |
| 429 | Rate limit reached. Slow down and retry. |
| 5xx | Our side. Retry with the same `Idempotency-Key`. |

### Acceptable use
The API is for transactional mail people expect from you. Newsletters, bought lists and unsolicited mail are not
allowed; accounts that send them are paused.
"""

TAGS = [
    {"name": "Emails", "description": "Send email and look up what you sent."},
    {"name": "Templates", "description": "Saved subjects and bodies with {{ placeholders }}, sent by name."},
    {"name": "Suppressions", "description": "Addresses we will not send to: they bounced, complained, or you "
                                            "added them."},
    {"name": "Account", "description": "Your sending domains and this month's usage."},
]


async def caller(request: Request, db: DB, authorization: Annotated[str | None, Header(
        description="Bearer km_live_... (your API key)")] = None) -> service.Caller:
    return await service.authenticate(db, authorization, ips.client_ip(request))


Caller = Annotated[service.Caller, Depends(caller)]
router = APIRouter()

ERRORS: dict[int | str, dict[str, Any]] = {401: {"description": "Missing or invalid API key"},
          403: {"description": "IP address, sender or account not allowed"},
          402: {"description": "No emails left this month: buy more in the dashboard"},
          429: {"description": "Rate limit reached"}}


@router.post("/emails", response_model=EmailAccepted, status_code=status.HTTP_202_ACCEPTED, tags=["Emails"],
             summary="Send an email", responses=ERRORS)
async def send_email(body: SendEmail, c: Caller, db: DB,
                     idempotency_key: Annotated[str | None, Header(max_length=200)] = None) -> EmailAccepted:
    """Queues the email and returns its id at once. It is usually handed to the mail server within seconds;
    follow it with `GET /v1/emails/{id}`."""
    msg = await service.send(db, c, body, idempotency_key)
    return EmailAccepted(id=msg.id, status=msg.status, scheduled_at=msg.scheduled_at, suppressed=msg.suppressed)


@router.get("/emails/{email_id}", response_model=EmailDetail, tags=["Emails"], summary="Get an email",
            responses={404: {"description": "No such email in your account"}})
async def get_email(email_id: uuid.UUID, c: Caller, db: DB) -> EmailDetail:
    """The email with what happened to each recipient (events)."""
    return await email_detail(db, c.account.id, email_id)


@router.post("/emails/{email_id}/cancel", response_model=EmailOut, tags=["Emails"],
             summary="Cancel a scheduled email",
             responses={404: {"description": "No such email in your account"},
                        409: {"description": "The email is not scheduled (it has gone, or was canceled)"}})
async def cancel_email(email_id: uuid.UUID, c: Caller, db: DB) -> EmailOut:
    """Only while its status is scheduled. Once canceled it no longer counts, and any bought emails it used are
    given back."""
    return EmailOut.model_validate(await service.cancel(db, c.account.id, email_id, c.actor()))


@router.get("/emails", response_model=EmailList, tags=["Emails"], summary="List emails")
async def list_emails(c: Caller, db: DB, status: Annotated[str | None, Query(
                          description="scheduled, queued, sent, failed or canceled")] = None,
                      q: Annotated[str | None, Query(max_length=120,
                                                     description="Search subject, sender or recipient")] = None,
                      limit: Annotated[int, Query(ge=1, le=100)] = 50,
                      offset: Annotated[int, Query(ge=0)] = 0) -> EmailList:
    """Newest first."""
    rows, total = await service.list_messages(db, c.account.id, status, q, limit, offset)
    return EmailList(items=[EmailOut.model_validate(m) for m in rows], total=total)


@router.get("/domains", response_model=list[SendingDomain], tags=["Account"], summary="List sending domains")
async def list_domains(c: Caller, db: DB) -> list[SendingDomain]:
    rows = await service.sending_domains(db, c.account.id)
    return [SendingDomain(name=d.name, status=d.status, can_send=d.status in service.SENDABLE
                          and (c.key.domain_id is None or c.key.domain_id == d.id)) for d in rows]


@router.get("/usage", response_model=Usage, tags=["Account"], summary="This month's usage")
async def get_usage(c: Caller, db: DB) -> Usage:
    return Usage(**await service.usage(db, c.account, c.plan))


@router.get("/suppressions", response_model=SuppressionList, tags=["Suppressions"],
            summary="List suppressed addresses")
async def list_suppressions(c: Caller, db: DB, q: Annotated[str | None, Query(max_length=120)] = None,
                            reason: Annotated[str | None, Query(description="bounce, complaint or manual")] = None,
                            limit: Annotated[int, Query(ge=1, le=100)] = 50,
                            offset: Annotated[int, Query(ge=0)] = 0) -> SuppressionList:
    rows, total = await service.list_suppressions(db, c.account.id, q, reason, limit, offset)
    return SuppressionList(items=[SuppressionOut.model_validate(r) for r in rows], total=total)


@router.post("/suppressions", response_model=SuppressionOut, status_code=status.HTTP_201_CREATED,
             tags=["Suppressions"], summary="Suppress an address")
async def add_suppression(body: SuppressionIn, c: Caller, db: DB) -> SuppressionOut:
    """For example when someone asks not to be emailed. Adding one twice is fine."""
    return SuppressionOut.model_validate(await service.add_suppression(db, c.account.id, body.email, c.actor()))


@router.delete("/suppressions/{email}", status_code=status.HTTP_204_NO_CONTENT, tags=["Suppressions"],
               summary="Remove a suppressed address", responses={404: {"description": "Not on the list"}})
async def remove_suppression(email: str, c: Caller, db: DB) -> None:
    """Only once you know the address works again: mailing dead addresses gets your domain blocked."""
    await service.remove_suppression(db, c.account.id, email, c.actor())


@router.get("/templates", response_model=list[TemplateOut], tags=["Templates"], summary="List templates")
async def list_templates(c: Caller, db: DB) -> list[TemplateOut]:
    return [service.template_out(t) for t in await service.list_templates(db, c.account.id)]


@router.get("/templates/{name}", response_model=TemplateOut, tags=["Templates"], summary="Get a template",
            responses={404: {"description": "No template by that name or id"}})
async def get_template(name: str, c: Caller, db: DB) -> TemplateOut:
    return service.template_out(await service.get_template(db, c.account.id, name))


@router.post("/templates", response_model=TemplateOut, status_code=status.HTTP_201_CREATED, tags=["Templates"],
             summary="Create a template", responses={409: {"description": "That name is taken"}})
async def create_template(body: TemplateIn, c: Caller, db: DB) -> TemplateOut:
    return service.template_out(await service.create_template(db, c.account.id, body, c.actor()))


@router.patch("/templates/{name}", response_model=TemplateOut, tags=["Templates"], summary="Update a template",
              responses={404: {"description": "No template by that name or id"}})
async def update_template(name: str, body: TemplatePatch, c: Caller, db: DB) -> TemplateOut:
    """Send only the fields to change. Emails already sent keep what they were sent with."""
    return service.template_out(await service.update_template(db, c.account.id, name, body, c.actor()))


@router.delete("/templates/{name}", status_code=status.HTTP_204_NO_CONTENT, tags=["Templates"],
               summary="Delete a template", responses={404: {"description": "No template by that name or id"}})
async def delete_template(name: str, c: Caller, db: DB) -> None:
    await service.delete_template(db, c.account.id, name, c.actor())


@router.get("/ip", response_model=CallerIp, tags=["Account"], summary="Your IP address")
async def my_ip(request: Request) -> CallerIp:
    """The address your request came from, as the API sees it: add it to your key's allowed IPs.
    Needs no API key."""
    return CallerIp(ip=ips.client_ip(request) or "")


def create_public_app() -> FastAPI:
    api = FastAPI(title="KitoMail Email API", version="1.0.0", description=DESCRIPTION, openapi_tags=TAGS,
                  docs_url=None, redoc_url=None, openapi_url="/openapi.json",
                  servers=[{"url": "https://api.kitomailer.com/v1"}], root_path_in_servers=False)
    install_handlers(api)
    api.include_router(router)
    return api
