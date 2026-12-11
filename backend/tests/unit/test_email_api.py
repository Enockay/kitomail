import base64
from datetime import UTC, datetime, timedelta

import pytest

from app.core.errors import AppError
from app.modules.transactional.models import ApiMessage
from app.modules.transactional.schemas import SendEmail
from app.modules.transactional.service import _address, daily_limit, day_start
from app.workers.tasks.transactional import _QUEUED_AS, build_mime

NOW = datetime(2026, 12, 12, 15, 30, tzinfo=UTC)


def test_new_accounts_ramp_up_to_the_plan_limit():
    assert daily_limit(1000, NOW - timedelta(days=2), NOW) == 100
    assert daily_limit(1000, NOW - timedelta(days=10), NOW) == 300
    assert daily_limit(1000, NOW - timedelta(days=30), NOW) == 1000
    assert daily_limit(100, NOW - timedelta(days=10), NOW) == 100   # never above the plan


def test_day_starts_at_midnight_utc():
    assert day_start(NOW) == datetime(2026, 12, 12, tzinfo=UTC)


def test_addresses_with_names_and_bad_ones():
    assert _address("Acme Orders <Orders@Acme.co.ke>", "from") == ("Acme Orders", "Orders@Acme.co.ke")
    assert _address("Jane@Example.com", "to") == (None, "jane@example.com")
    for bad in ["jane", "jane@localhost", "@acme.co.ke", "a b@acme.co.ke"]:
        with pytest.raises(AppError):
            _address(bad, "to")


def test_from_is_read_from_the_json_key_and_lists_accept_one_string():
    body = SendEmail.model_validate({"from": "a@acme.co.ke", "to": "b@example.com", "subject": "Hi", "text": "x"})
    assert body.from_ == "a@acme.co.ke" and body.to == ["b@example.com"] and body.cc == []


def _msg(**content) -> ApiMessage:
    return ApiMessage(id="0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a", from_email="orders@acme.co.ke",
                      from_name="Acme Orders", to=["jane@example.com"], cc=["boss@example.com"],
                      bcc=["audit@acme.co.ke"], reply_to="support@acme.co.ke", subject="Order 1042",
                      content=content)


def test_mime_has_both_bodies_attachment_and_no_bcc_header():
    pdf = base64.b64encode(b"%PDF-1.4 test").decode()
    msg = build_mime(_msg(text="Hi Jane", html="<p>Hi Jane</p>", headers={"X-Order-Id": "1042"},
                          attachments=[{"filename": "invoice.pdf", "content": pdf, "content_type": None}]))
    assert msg["From"] == "Acme Orders <orders@acme.co.ke>"
    assert msg["Cc"] == "boss@example.com" and msg["Bcc"] is None
    assert msg["Reply-To"] == "support@acme.co.ke" and msg["X-Order-Id"] == "1042"
    assert msg["Message-ID"] == "<0193b2a4-7c1e-7d4a-9f3e-2b8c1d0e5f6a@acme.co.ke>"
    types = [p.get_content_type() for p in msg.walk()]
    assert "text/plain" in types and "text/html" in types and "application/pdf" in types


def test_html_only_message():
    msg = build_mime(_msg(html="<b>Code: 123456</b>"))
    assert msg.get_content_type() == "text/html"


def test_postfix_queue_id_is_read_from_the_reply():
    assert _QUEUED_AS.search("2.0.0 Ok: queued as 4XkL9Z1abcz").group(1) == "4XkL9Z1abcz"
