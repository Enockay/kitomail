# ruff: noqa: E501 - email HTML keeps each element and its inline style on one line
"""Branded platform emails. One layout for all of them, built for email clients: tables, inline styles,
no web fonts or images (Gmail and Outlook block or strip them), a button that still works when CSS is
dropped, and a plain-text copy of every message."""

from dataclasses import dataclass, field
from datetime import datetime
from html import escape

NAVY = "#0E1A2B"
PRIMARY = "#3556E8"
TEXT = "#0E1A2B"
MUTED = "#5A6A82"
BG = "#F3F5F9"
BORDER = "#E4E8F0"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"


@dataclass
class Section:
    """A titled block under the main button: more steps, a table of settings, or a second link."""
    title: str
    paragraphs: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    rows: list[tuple[str, str]] = field(default_factory=list)   # label, value (shown in monospace)
    link_text: str | None = None
    link_url: str | None = None


@dataclass
class Email:
    subject: str
    preheader: str                    # the grey preview line next to the subject in the inbox
    heading: str
    paragraphs: list[str]
    button_text: str
    button_url: str
    greeting: str | None = None
    steps: list[str] = field(default_factory=list)
    note: str | None = None           # small print under the button: expiry, "not you?"
    footer: str = "You are receiving this because this address is used for a KitoMail account."
    sections: list[Section] = field(default_factory=list)


def _p(text: str, *, size: int = 16, color: str = TEXT, margin: str = "0 0 16px") -> str:
    return (f'<p style="margin:{margin};font-family:{FONT};font-size:{size}px;line-height:1.6;color:{color};">'
            f"{escape(text)}</p>")


def _steps(steps: list[str]) -> str:
    if not steps:
        return ""
    rows = "".join(
        f'<tr><td width="34" valign="top" style="padding:0 0 12px;">'
        f'<div style="width:24px;height:24px;border-radius:12px;background:#E8EDFF;color:{PRIMARY};'
        f'font-family:{FONT};font-size:13px;font-weight:700;line-height:24px;text-align:center;">{i}</div></td>'
        f'<td valign="top" style="padding:2px 0 12px;font-family:{FONT};font-size:15px;line-height:1.5;color:{TEXT};">'
        f"{escape(s)}</td></tr>"
        for i, s in enumerate(steps, 1))
    return f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:4px 0 12px;">{rows}</table>'


def _section(sec: Section) -> str:
    out = (f'<h2 style="margin:28px 0 12px;padding-top:24px;border-top:1px solid {BORDER};font-family:{FONT};'
           f'font-size:18px;line-height:1.3;font-weight:800;color:{TEXT};">{escape(sec.title)}</h2>')
    out += "".join(_p(p, size=15) for p in sec.paragraphs) + _steps(sec.steps)
    if sec.rows:
        rows = "".join(
            f'<tr><td valign="top" style="padding:9px 12px;border-bottom:1px solid {BORDER};font-family:{FONT};'
            f'font-size:13.5px;color:{MUTED};white-space:nowrap;">{escape(k)}</td>'
            f'<td valign="top" style="padding:9px 12px;border-bottom:1px solid {BORDER};font-family:Menlo,Consolas,'
            f'monospace;font-size:13.5px;color:{TEXT};overflow-wrap:anywhere;">{escape(v)}</td></tr>'
            for k, v in sec.rows)
        out += (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:4px 0 8px;'
                f'border:1px solid {BORDER};border-radius:10px;border-collapse:separate;background:#FAFBFD;">{rows}</table>')
    if sec.link_text and sec.link_url:
        out += (f'<p style="margin:4px 0 0;font-family:{FONT};font-size:15px;font-weight:700;">'
                f'<a href="{escape(sec.link_url, quote=True)}" target="_blank" style="color:{PRIMARY};'
                f'text-decoration:none;">{escape(sec.link_text)} &rarr;</a></p>')
    return out


def render(e: Email) -> tuple[str, str]:
    """Return (plain text, html)."""
    url = escape(e.button_url, quote=True)
    steps_html = _steps(e.steps)
    sections_html = "".join(_section(sec) for sec in e.sections)

    body = "".join(_p(p) for p in e.paragraphs)
    greeting = _p(e.greeting) if e.greeting else ""
    note = _p(e.note, size=13, color=MUTED, margin="20px 0 0") if e.note else ""

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light only">
<title>{escape(e.subject)}</title></head>
<body style="margin:0;padding:0;background:{BG};-webkit-text-size-adjust:100%;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:{BG};">{escape(e.preheader)}&#8199;&#847;&#8199;&#847;&#8199;&#847;&#8199;&#847;</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG};">
<tr><td align="center" style="padding:32px 16px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;">
    <tr><td style="padding:0 4px 20px;">
      <table role="presentation" cellpadding="0" cellspacing="0"><tr>
        <td width="36" height="36" align="center" valign="middle" style="background:{PRIMARY};border-radius:10px;font-family:{FONT};font-size:18px;font-weight:800;color:#ffffff;">K</td>
        <td style="padding-left:10px;font-family:{FONT};font-size:18px;font-weight:800;color:{NAVY};">KitoMail</td>
      </tr></table>
    </td></tr>
    <tr><td style="background:#ffffff;border:1px solid {BORDER};border-radius:16px;overflow:hidden;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
        <tr><td style="height:6px;background:{PRIMARY};background-image:linear-gradient(90deg,{PRIMARY},#5EEAD4);font-size:0;line-height:0;">&nbsp;</td></tr>
        <tr><td style="padding:36px 36px 32px;">
          <h1 style="margin:0 0 20px;font-family:{FONT};font-size:26px;line-height:1.25;font-weight:800;letter-spacing:-0.5px;color:{TEXT};">{escape(e.heading)}</h1>
          {greeting}{body}{steps_html}
          <table role="presentation" cellpadding="0" cellspacing="0" style="margin:12px 0 0;"><tr>
            <td align="center" bgcolor="{PRIMARY}" style="border-radius:10px;">
              <a href="{url}" target="_blank" style="display:inline-block;padding:15px 28px;font-family:{FONT};font-size:16px;font-weight:700;color:#ffffff;text-decoration:none;border-radius:10px;">{escape(e.button_text)} &rarr;</a>
            </td></tr></table>
          {sections_html}
          {note}
          <p style="margin:24px 0 0;padding-top:20px;border-top:1px solid {BORDER};font-family:{FONT};font-size:13px;line-height:1.6;color:{MUTED};">
            Button not working? Copy this link into your browser:<br>
            <a href="{url}" style="color:{PRIMARY};word-break:break-all;">{url}</a></p>
        </td></tr>
      </table>
    </td></tr>
    <tr><td style="padding:24px 8px 0;font-family:{FONT};font-size:12.5px;line-height:1.6;color:{MUTED};text-align:center;">
      {escape(e.footer)}<br>KitoMail by Blackie Networks &middot; Built in Kenya
    </td></tr>
  </table>
</td></tr></table>
</body></html>"""

    text_parts = [e.heading, ""]
    if e.greeting:
        text_parts += [e.greeting, ""]
    for p in e.paragraphs:
        text_parts += [p, ""]
    for i, s in enumerate(e.steps, 1):
        text_parts.append(f"{i}. {s}")
    if e.steps:
        text_parts.append("")
    text_parts += [f"{e.button_text}:", e.button_url, ""]
    for sec in e.sections:
        text_parts += [sec.title.upper(), ""]
        text_parts += [x for p in sec.paragraphs for x in (p, "")]
        text_parts += [f"{i}. {st}" for i, st in enumerate(sec.steps, 1)]
        text_parts += [f"{k}: {v}" for k, v in sec.rows]
        if sec.link_text and sec.link_url:
            text_parts += [f"{sec.link_text}: {sec.link_url}"]
        text_parts.append("")
    if e.note:
        text_parts += [e.note, ""]
    text_parts += ["--", e.footer, "KitoMail by Blackie Networks"]
    return "\n".join(text_parts), html


def first_name(full_name: str | None) -> str | None:
    name = (full_name or "").strip().split(" ")[0]
    return f"Hi {name}," if name else None


def verify_email(full_name: str | None, link: str) -> Email:
    return Email(
        subject="Confirm your email for KitoMail",
        preheader="One click and you can add your domain.",
        heading="Confirm your email",
        greeting=first_name(full_name),
        paragraphs=["Welcome to KitoMail. Confirm this is your email address and you can add your domain "
                    "and create your first mailboxes."],
        button_text="Confirm my email",
        button_url=link,
        note="This link works for 48 hours. If you did not sign up for KitoMail, you can safely ignore this email.",
        footer="You are receiving this because this address was used to sign up for KitoMail.",
    )


def reset_password(full_name: str | None, link: str) -> Email:
    return Email(
        subject="Reset your KitoMail password",
        preheader="This link works for 1 hour.",
        heading="Reset your password",
        greeting=first_name(full_name),
        paragraphs=["We got a request to reset the password for your KitoMail account. "
                    "Choose a new one with the button below."],
        button_text="Choose a new password",
        button_url=link,
        note="This link works for 1 hour and can be used once. If you did not ask for this, ignore this email: "
             "your password stays the same.",
    )


def invite(full_name: str | None, account_name: str, link: str) -> Email:
    return Email(
        subject="Your KitoMail account is ready",
        preheader="Choose a password to sign in.",
        heading="Welcome to KitoMail",
        greeting=first_name(full_name),
        paragraphs=[f"We have set up a KitoMail account for {account_name}. "
                    "Choose a password with the button below, then sign in to add your domain and mailboxes."],
        button_text="Choose my password",
        button_url=link,
        note="This link works for 7 days and can be used once. If you were not expecting this, ignore this email.",
    )


def setup_link(address: str, link: str, webmail: str | None = None) -> Email:
    return Email(
        subject=f"Set up {address} on your phone or computer",
        preheader="Open the link on the device you want to use.",
        heading=f"{address} is ready",
        paragraphs=["The mailbox is ready to use. Open the link below on the phone or computer where you want "
                    "to read this mail.",
                    f"We also sent a welcome email with these directions into {address} itself."],
        steps=["Open the link on that device.",
               "On iPhone or Mac, tap to install the profile. On other devices, follow the steps shown.",
               "Type the mailbox password when your mail app asks for it."],
        button_text="Set up this mailbox",
        button_url=link,
        note=(f"No app at hand? Read and send mail in any browser at {webmail}, with the address and its password. "
              if webmail else "") + "The link expires in 7 days. It never contains the password.",
    )


def mailbox_welcome(address: str, display_name: str | None, organisation: str, webmail: str,
                    setup_url: str, mail_host: str) -> Email:
    """Sent into the new mailbox itself (and, if asked, a copy to the person's own address)."""
    host = webmail.replace("https://", "").replace("http://", "")
    return Email(
        subject=f"Welcome to your new email address, {address}",
        preheader="How to read your mail in a browser and on your phone, and the settings for any mail app.",
        heading="Your new email address is ready",
        greeting=first_name(display_name),
        paragraphs=[f"{organisation} has set up {address} for you. This is your work email address: share it with "
                    "customers and colleagues, and use it for everything to do with your work.",
                    f"To read and send mail from any computer, go to {host} and sign in with your full email "
                    "address and the password you were given. There is nothing to install."],
        button_text="Open my mailbox",
        button_url=webmail,
        sections=[
            Section("Put it on your phone",
                    paragraphs=["Your phone's own mail app gets new mail the moment it arrives."],
                    steps=["Open this email on your phone and tap Set up my phone below.",
                           "On an iPhone, tap Install profile and follow the prompts. On Android, follow the steps "
                           "shown for your app.",
                           "Type your password when the mail app asks for it."],
                    link_text="Set up my phone", link_url=setup_url),
            Section("Settings for other mail apps",
                    paragraphs=["Outlook, Thunderbird, Apple Mail and most other apps set themselves up from your "
                                "email address and password. If one asks for details, use these:"],
                    rows=[("Email and username", address),
                          ("Incoming (IMAP)", f"{mail_host}, port 993, SSL/TLS"),
                          ("Outgoing (SMTP)", f"{mail_host}, port 465, SSL/TLS"),
                          ("Or outgoing", f"{mail_host}, port 587, STARTTLS"),
                          ("Password", "The one you were given")]),
            Section("Keep your mailbox safe",
                    steps=["Never share your password. KitoMail will never ask for it by email, phone or message.",
                           "Be careful with emails that urge you to sign in or pay quickly, even when they look "
                           "familiar.",
                           f"Forgot your password? Ask whoever manages email at {organisation} to set a new one."]),
        ],
        note="The phone setup link works for 7 days and never contains your password. After that, ask for a new one.",
        footer=f"You are receiving this because {organisation} created this mailbox on KitoMail.",
    )


def dns_review(full_name: str | None, domain: str, changes: list[str], link: str) -> Email:
    return Email(
        subject=f"{domain}: a DNS record needs your OK",
        preheader="One record changed. Review the fix and apply it in one click.",
        heading="A DNS record needs your OK",
        greeting=first_name(full_name),
        paragraphs=[f"A record for {domain} no longer matches what email needs. We prepared the fix, but it "
                    "touches a record your other services may also use, so we wait for you before changing it."],
        steps=changes,
        button_text="Review the fix",
        button_url=link,
        note="Records only KitoMail uses are put back automatically. Until this is applied, some mail from "
             f"{domain} may be marked as spam.",
    )


def sending_paused(full_name: str | None, address: str, reason: str, link: str) -> Email:
    return Email(
        subject=f"We paused sending from {address}",
        preheader="It sent far more mail than usual. Incoming mail still arrives.",
        heading="Sending is paused for one mailbox",
        greeting=first_name(full_name),
        paragraphs=[f"{address} sent much more mail in the last hour than usual. {reason} That often means "
                    "someone else has its password, so we paused sending to protect your domain's reputation. "
                    "Incoming mail still arrives as normal."],
        steps=["If you did not send this mail, change the mailbox password first.",
               "Then open the mailbox in KitoMail and press Resume sending."],
        button_text="Open the mailbox",
        button_url=link,
        note="If this was a planned mailing, you can resume at once. Large mailings are better sent through a "
             "newsletter service.",
    )


def api_key_alert(full_name: str | None, account_name: str, action: str, key_name: str, by: str, when: str,
                  allowed_ips: list[str], link: str) -> Email:
    created = action == "created"
    what = "A new API key was created" if created else "An API key can now be used from different addresses"
    return Email(
        subject=f"Security alert: {'new API key' if created else 'API key addresses changed'} on {account_name}",
        preheader=f"{by} {'created' if created else 'changed'} the key \u201c{key_name}\u201d. Not you? Revoke it now.",
        heading=what,
        greeting=first_name(full_name),
        paragraphs=[f"{by} {'created' if created else 'changed the allowed IP addresses of'} the Email API key "
                    f"\u201c{key_name}\u201d on {account_name}. A key lets an app send email from your domains."],
        steps=["If this was you or someone on your team, there is nothing to do.",
               "If not, open Email API in KitoMail and revoke the key at once.",
               "Then change your KitoMail password, because someone used your account."],
        button_text="Review API keys",
        button_url=link,
        sections=[Section(title="Details", rows=[("Key", key_name), ("By", by), ("When", when),
                                                 *[("Allowed IP", ip) for ip in allowed_ips]])],
        note="We send this alert to the account owner and to whoever made the change, every time.",
    )


def api_sending_paused(full_name: str | None, account_name: str, reason: str, link: str) -> Email:
    return Email(
        subject=f"We paused Email API sending for {account_name}",
        preheader="Too much of your API email bounced or was reported as spam. Your mailboxes are not affected.",
        heading="Email API sending is paused",
        greeting=first_name(full_name),
        paragraphs=[f"{reason} To protect your domains' reputation, and everyone else's on our servers, we paused "
                    f"sending through the Email API for {account_name}. Your mailboxes send and receive as normal.",
                    "Addresses that bounced or complained are already on your suppression list, so they will not "
                    "be mailed again."],
        steps=["Check where your app gets its addresses: only email people who signed up with you.",
               "Remove old or bought lists.",
               "Reply to this email or contact KitoMail support to turn sending back on."],
        button_text="Open Email API",
        button_url=link,
    )


def _kes(cents: int, currency: str = "KES") -> str:
    if currency == "USD":
        return f"US${cents / 100:,.2f}".replace(".00", "")
    return f"{currency} {cents / 100:,.0f}" if cents % 100 == 0 else f"{currency} {cents / 100:,.2f}"


def _day(d: datetime) -> str:
    return f"{d.day} {d:%b %Y}"


def payment_received(full_name: str | None, plan_name: str, months: int, amount_cents: int, currency: str,
                     paid_until: datetime, reference: str, link: str) -> Email:
    period = "1 month" if months == 1 else f"{months} months"
    return Email(
        subject=f"Payment received: KitoMail {plan_name}, {period}",
        preheader=f"{_kes(amount_cents, currency)} paid. Your plan runs until {_day(paid_until)}.",
        heading="Thank you, your payment went through",
        greeting=first_name(full_name),
        paragraphs=[f"We received {_kes(amount_cents, currency)} for {period} of the {plan_name} plan. "
                    f"Your plan now runs until {_day(paid_until)}."],
        steps=[f"Plan: {plan_name}", f"Paid: {_kes(amount_cents, currency)}", f"Valid until: {_day(paid_until)}",
               f"Reference: {reference}"],
        button_text="View billing",
        button_url=link,
        note="Keep this email as your receipt.",
    )


def api_emails_received(full_name: str | None, emails: int, amount_cents: int, currency: str, balance: int,
                        reference: str, link: str) -> Email:
    return Email(
        subject=f"Payment received: {emails:,} Email API emails",
        preheader=f"{_kes(amount_cents, currency)} paid. You now have {balance:,} bought emails.",
        heading="Thank you, your emails are ready",
        greeting=first_name(full_name),
        paragraphs=[f"We received {_kes(amount_cents, currency)} and added {emails:,} emails to your Email API "
                    f"balance. You now have {balance:,} bought emails. They never expire and are used only after "
                    "the emails your plan includes each month."],
        steps=[f"Emails added: {emails:,}", f"Paid: {_kes(amount_cents, currency)}",
               f"Bought emails now: {balance:,}", f"Reference: {reference}"],
        button_text="Open Email API",
        button_url=link,
        note="Keep this email as your receipt.",
    )


def support_received(full_name: str | None, number: str, kind: str, subject: str, message: str,
                     link: str) -> Email:
    idea = kind == "idea"
    quoted = message if len(message) <= 600 else message[:600] + "..."
    return Email(
        subject=f"[{number}] We got your {'idea' if idea else 'message'}: {subject}",
        preheader=("Thank you. Reply to this email to add anything." if idea
                   else "We'll reply by email. Reply to this email to add anything."),
        heading="Thank you for your idea" if idea else "We got your message",
        greeting=first_name(full_name),
        paragraphs=[("We read every suggestion and use them to decide what to build next." if idea
                     else "Our team will reply to this email address. If you think of anything else, reply to this "
                          "email and keep the reference in the subject."),
                    f"What you wrote: \u201c{quoted}\u201d"],
        steps=[f"Reference: {number}", f"Subject: {subject}"],
        button_text="Open KitoMail",
        button_url=link,
        footer="You are receiving this because you contacted KitoMail support.",
    )


def support_inbox(number: str, kind: str, topic: str, subject: str, message: str, who: str, account: str,
                  plan: str, page: str | None, admin_link: str) -> Email:
    """To the support team. Reply-To is the customer, so answering is just hitting reply."""
    rows = [("From", who), ("Account", account), ("Plan", plan), ("Topic", topic), ("Reference", number)]
    if page:
        rows.append(("Asked from", page))
    return Email(
        subject=f"[{number}] {'Idea' if kind == 'idea' else 'Support'} - {topic}: {subject}",
        preheader=f"From {who} ({account}). Reply to answer them directly.",
        heading=subject,
        paragraphs=message.split("\n\n"),
        sections=[Section(title="Details", rows=rows)],
        button_text="Open in admin",
        button_url=admin_link,
        note="Reply to this email to answer the customer directly. Close it in admin once it's done.",
        footer="Sent by the Support button in the KitoMail dashboard.",
    )


def renewal_reminder(full_name: str | None, paid_until: datetime, link: str) -> Email:
    return Email(
        subject=f"Your KitoMail plan ends on {_day(paid_until)}",
        preheader="Renew with M-Pesa, Airtel Money or a card to keep sending mail.",
        heading="Your plan ends soon",
        greeting=first_name(full_name),
        paragraphs=[f"Your KitoMail plan ends on {_day(paid_until)}. After that your mailboxes keep receiving mail, "
                    "but they stop sending until the plan is renewed.",
                    "You can pay with M-Pesa, Airtel Money or a Visa or Mastercard card. Paying early adds the "
                    "months after your current end date, so you lose no days."],
        button_text="Renew now",
        button_url=link,
    )


def subscription_ended(full_name: str | None, link: str) -> Email:
    return Email(
        subject="Your KitoMail plan has ended: sending is paused",
        preheader="Mail still arrives. Renew to start sending again.",
        heading="Your plan has ended",
        greeting=first_name(full_name),
        paragraphs=["Your KitoMail plan has ended, so your mailboxes can no longer send mail. Incoming mail still "
                    "arrives and nothing has been deleted.",
                    "Renew with M-Pesa, Airtel Money or a card and sending starts again within a minute."],
        button_text="Renew now",
        button_url=link,
    )
