"""Platform email sender. Called from workers only, never from the API process.
Later this goes through RelayProvider.send_platform_mail (section 10.4)."""

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import TYPE_CHECKING

from app.config import settings

if TYPE_CHECKING:
    from app.modules.notifications.templates import Email


def send_email(to: str, subject: str, text: str, html: str | None = None, reply_to: str | None = None) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.mail_from, to, subject
    if reply_to:
        msg["Reply-To"] = reply_to
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(domain=settings.platform_domain)
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")

    ctx = ssl.create_default_context()
    if settings.smtp_tls:
        server: smtplib.SMTP = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20, context=ctx)
    else:
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
    with server:
        if not settings.smtp_tls and server.has_extn("starttls"):
            server.starttls(context=ctx)
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_pass)
        server.send_message(msg)


def send_template(to: str, email: "Email", reply_to: str | None = None) -> None:
    from app.modules.notifications.templates import render
    text, html = render(email)
    send_email(to, email.subject, text, html, reply_to=reply_to)
