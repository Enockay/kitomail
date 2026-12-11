import uuid

from app.config import settings
from app.modules.transactional import reports

MID = uuid.UUID("01a266aa-047d-7b7e-a482-68fea9b1cc72")


def dsn(action: str, status: str, diagnostic: str, rcpt: str = "nobody@gmail.com", envid: bool = True) -> bytes:
    env = f"Original-Envelope-Id: {MID.hex}\n" if envid else ""
    return f"""From: MAILER-DAEMON@mail.kitomailer.com (Mail Delivery System)
Subject: Undelivered Mail Returned to Sender
To: {reports.bounce_address(MID)}
MIME-Version: 1.0
Content-Type: multipart/report; report-type=delivery-status;
\tboundary="B1"

--B1
Content-Description: Notification
Content-Type: text/plain; charset=us-ascii

This is the mail system at host mail.kitomailer.com.

--B1
Content-Description: Delivery report
Content-Type: message/delivery-status

Reporting-MTA: dns; mail.kitomailer.com
X-Postfix-Queue-ID: 4F1A2B
{env}Arrival-Date: Fri, 11 Dec 2026 20:00:00 +0000 (UTC)

Final-Recipient: rfc822; {rcpt}
Original-Recipient: rfc822;{rcpt.upper()}
Action: {action}
Status: {status}
Remote-MTA: dns; gmail-smtp-in.l.google.com
Diagnostic-Code: smtp; {diagnostic}

--B1
Content-Description: Undelivered Message Headers
Content-Type: text/rfc822-headers

Message-ID: <{MID}@acme.co.ke>
Subject: Order 1042

--B1--
""".encode()


def test_bounce_address_round_trip_and_forgery():
    addr = reports.bounce_address(MID)
    assert addr.endswith("@" + settings.bounce_domain) and addr.startswith("b+")
    assert reports.message_for(addr) == MID
    assert reports.message_for(f"<{addr.upper()}>") == MID
    assert reports.message_for(addr.replace(".", "x", 1)) is None                       # broken signature
    other = uuid.uuid4()
    assert reports.message_for(f"b+{other.hex}.{addr.split('.')[1].split('@')[0]}@{settings.bounce_domain}") is None
    assert reports.message_for(addr.replace(settings.bounce_domain, "evil.com")) is None
    assert reports.message_for("postmaster@" + settings.bounce_domain) is None


def test_hard_bounce():
    [r] = reports.parse(dsn("failed", "5.1.1", "550-5.1.1 The email account that you tried to reach does\n"
                                               "    not exist."))
    assert (r.type, r.recipient, r.status_code, r.message_ref) == ("bounced", "nobody@gmail.com", "5.1.1", MID)
    assert r.hard and r.detail.startswith("550-5.1.1 The email account") and "does not exist" in r.detail


def test_soft_and_policy_bounces_are_not_hard():
    [r] = reports.parse(dsn("failed", "4.4.7", "delivery temporarily suspended"))
    assert r.type == "bounced" and not r.hard
    [r] = reports.parse(dsn("failed", "5.7.1", "550 5.7.1 Message rejected as spam"))
    assert not r.hard   # about the message or our reputation, not the address


def test_relayed_counts_as_delivered_and_delay_as_deferred():
    [r] = reports.parse(dsn("relayed", "2.0.0", "250 2.0.0 OK", rcpt="jane@example.com"))
    assert (r.type, r.recipient, r.message_ref) == ("delivered", "jane@example.com", MID)
    [r] = reports.parse(dsn("delayed", "4.2.2", "452 4.2.2 Mailbox full"))
    assert r.type == "deferred"


def test_message_found_from_returned_headers_without_envelope_id():
    [r] = reports.parse(dsn("failed", "5.1.1", "550 no such user", envid=False))
    assert r.message_ref == MID


def test_complaint_feedback_report():
    raw = f"""From: staff@hotmail.com
Content-Type: multipart/report; report-type=feedback-report; boundary="F"

--F
Content-Type: text/plain

This is an email abuse report.
--F
Content-Type: message/feedback-report

Feedback-Type: abuse
User-Agent: Hotmail FBL
Version: 1
Original-Rcpt-To: <Jane@Example.com>

--F
Content-Type: message/rfc822

From: orders@acme.co.ke
Message-ID: <{MID}@acme.co.ke>
Subject: Order

Hello
--F--
""".encode()
    [r] = reports.parse(raw)
    assert (r.type, r.recipient, r.message_ref) == ("complained", "jane@example.com", MID)


def test_ordinary_mail_is_not_a_report():
    assert reports.parse(b"From: a@b.c\nSubject: hi\n\nout of office") == []
