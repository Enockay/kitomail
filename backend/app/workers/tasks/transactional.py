"""Delivers Email API messages: builds the MIME message and hands it to Postfix, which signs (rspamd DKIM)
and delivers it. Postfix's queue id is kept so delivery can be followed in its logs."""

import base64
import mimetypes
import re
import smtplib
import ssl
import uuid
from datetime import timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr, formatdate

from app.config import settings
from app.core.logging import log
from app.core.time import utcnow
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.auth.models import User
from app.modules.notifications import templates
from app.modules.notifications.email import send_template
from app.modules.transactional.models import ApiKey, ApiMessage
from app.workers.celery_app import celery

MAX_ATTEMPTS = 6
_QUEUED_AS = re.compile(r"queued as ([0-9A-Za-z]+)")


class TemporaryFailure(Exception):
    """The mail server said try later (4xx) or could not be reached."""


def build_mime(m: ApiMessage) -> EmailMessage:
    content = m.content or {}
    msg = EmailMessage()
    msg["From"] = formataddr((m.from_name, m.from_email)) if m.from_name else m.from_email
    msg["To"] = ", ".join(m.to)
    if m.cc:
        msg["Cc"] = ", ".join(m.cc)
    if m.reply_to:
        msg["Reply-To"] = m.reply_to
    msg["Subject"] = m.subject
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = f"<{m.id}@{m.from_email.rsplit('@', 1)[1]}>"
    for name, value in (content.get("headers") or {}).items():
        msg[name] = value.replace("\r", " ").replace("\n", " ")
    text, html = content.get("text"), content.get("html")
    if text:
        msg.set_content(text)
        if html:
            msg.add_alternative(html, subtype="html")
    else:
        msg.set_content(html or "", subtype="html")
    for a in content.get("attachments") or []:
        ctype = a.get("content_type") or mimetypes.guess_type(a["filename"])[0] or "application/octet-stream"
        maintype, _, subtype = ctype.partition("/")
        msg.add_attachment(base64.b64decode(a["content"]), maintype=maintype, subtype=subtype or "octet-stream",
                           filename=a["filename"])
    return msg


def _smtp() -> smtplib.SMTP:
    host = settings.api_smtp_host or settings.smtp_host
    port = settings.api_smtp_port or settings.smtp_port
    tls = settings.smtp_tls if settings.api_smtp_tls is None else settings.api_smtp_tls
    user = settings.api_smtp_user or settings.smtp_user
    password = settings.api_smtp_pass if settings.api_smtp_user else settings.smtp_pass
    ctx = ssl.create_default_context()
    server: smtplib.SMTP = (smtplib.SMTP_SSL(host, port, timeout=30, context=ctx) if tls
                            else smtplib.SMTP(host, port, timeout=30))
    if not tls and server.has_extn("starttls"):
        server.starttls(context=ctx)
    if user:
        server.login(user, password)
    return server


def submit(msg: EmailMessage, envelope_from: str, recipients: list[str]) -> str | None:
    """Returns Postfix's queue id. Raises TemporaryFailure (retry) or ValueError (permanent)."""
    try:
        server = _smtp()
    except (OSError, smtplib.SMTPException) as exc:
        raise TemporaryFailure(f"Could not reach the mail server: {exc}") from exc
    with server:
        try:
            server.ehlo_or_helo_if_needed()
            code, resp = server.mail(envelope_from)
            if code >= 400:
                raise (TemporaryFailure if code < 500 else ValueError)(
                    f"Sender refused: {code} {resp.decode(errors='replace')}")
            accepted = 0
            refused = []
            for rcpt in recipients:
                code, resp = server.rcpt(rcpt)
                if code < 400:
                    accepted += 1
                elif code < 500:
                    raise TemporaryFailure(f"{rcpt} deferred: {code} {resp.decode(errors='replace')}")
                else:
                    refused.append(f"{rcpt}: {resp.decode(errors='replace')}")
            if not accepted:
                raise ValueError("Every recipient was refused. " + "; ".join(refused))
            code, resp = server.data(msg.as_bytes())
            if code >= 400:
                raise (TemporaryFailure if code < 500 else ValueError)(
                    f"Message refused: {code} {resp.decode(errors='replace')}")
        except (OSError, smtplib.SMTPServerDisconnected) as exc:
            raise TemporaryFailure(f"The mail server dropped the connection: {exc}") from exc
        match = _QUEUED_AS.search(resp.decode(errors="replace"))
        return match.group(1) if match else None


@celery.task(name="app.workers.tasks.transactional.deliver", bind=True, max_retries=MAX_ATTEMPTS)
def deliver(self, payload: dict) -> None:
    message_id = uuid.UUID(payload["message_id"])
    with SyncSessionLocal.begin() as s:
        m = s.get(ApiMessage, message_id)
        if m is None or m.status != "queued":
            return
        m.attempts += 1
        mime = build_mime(m)
        envelope, recipients = m.from_email, list(dict.fromkeys(m.to + m.cc + m.bcc))
    try:
        queue_id = submit(mime, envelope, recipients)
    except TemporaryFailure as exc:
        if self.request.retries >= MAX_ATTEMPTS:
            _finish(message_id, "failed", error=f"Gave up after {MAX_ATTEMPTS + 1} tries: {exc}")
            return
        log.warning("api_email.retry", message_id=str(message_id), error=str(exc))
        raise self.retry(countdown=min(30 * 2 ** self.request.retries, 1800)) from exc
    except ValueError as exc:
        _finish(message_id, "failed", error=str(exc)[:1000])
        return
    _finish(message_id, "sent", queue_id=queue_id)


def _finish(message_id: uuid.UUID, status: str, error: str | None = None, queue_id: str | None = None) -> None:
    with SyncSessionLocal.begin() as s:
        m = s.get(ApiMessage, message_id)
        if m is None:
            return
        m.status, m.error, m.queue_id = status, error, queue_id
        m.content = None   # the body is not kept once the mail server has it (or it failed for good)
        if status == "sent":
            m.sent_at = utcnow()


EAT = timezone(timedelta(hours=3), "EAT")


@celery.task(name="app.workers.tasks.transactional.key_alert", autoretry_for=(OSError,), retry_backoff=30,
             max_retries=5)
def key_alert(payload: dict) -> None:
    """Tell the account owner, and whoever made the change, that a key was created or opened to new addresses."""
    with SyncSessionLocal() as s:
        key = s.get(ApiKey, uuid.UUID(payload["key_id"]))
        account = s.get(Account, key.account_id) if key else None
        if key is None or account is None:
            return
        by = s.get(User, uuid.UUID(payload["by_user_id"])) if payload.get("by_user_id") else None
        owner = s.get(User, account.owner_user_id)
        people = {u.email.lower(): u for u in (by, owner) if u is not None}
        when = (key.created_at if payload["action"] == "created" else utcnow()).astimezone(EAT)
        details = (account.name, payload["action"], key.name, by.email if by else "Someone",
                   when.strftime("%d %b %Y, %H:%M EAT"), list(key.allowed_ips))
        recipients = [(u.email, u.full_name) for u in people.values()]
    for to, full_name in recipients:
        send_template(to, templates.api_key_alert(full_name, *details, f"{settings.app_origin}/email-api"))
