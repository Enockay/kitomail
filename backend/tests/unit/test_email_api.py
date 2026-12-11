import base64
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.core.errors import AppError
from app.modules.transactional import ips
from app.modules.transactional.models import ApiMessage
from app.modules.transactional.schemas import ApiKeyIn, SendEmail
from app.modules.transactional.service import _address, day_start
from app.workers.tasks.transactional import _QUEUED_AS, build_mime

NOW = datetime(2026, 12, 12, 15, 30, tzinfo=UTC)


def test_allowed_ips_are_normalised():
    assert ips.normalise([" 203.0.113.7 ", "10.1.2.3/24", "2001:db8::1", "203.0.113.7", ""]) == \
        ["203.0.113.7/32", "10.1.2.0/24", "2001:db8::1/128"]


@pytest.mark.parametrize("entries, message", [
    ([], "at least one"), (["", " "], "at least one"), (["not-an-ip"], "not an IP"),
    (["0.0.0.0/0"], "too wide"), (["10.0.0.0/8"], "too wide"), (["2001:db8::/16"], "too wide"),
    ([f"10.0.0.{i}" for i in range(21)], "At most 20"),
])
def test_bad_allowlists_are_refused(entries, message):
    with pytest.raises(ValueError, match=message):
        ips.normalise(entries)


def test_key_needs_an_allowlist():
    with pytest.raises(ValueError):
        ApiKeyIn(name="Shop", allowed_ips=[], password="x")
    assert ApiKeyIn(name="Shop", allowed_ips=["198.51.100.4"], password="x").allowed_ips == ["198.51.100.4/32"]


def test_ip_matching():
    nets = ["203.0.113.0/24", "2001:db8::/48"]
    assert ips.allowed("203.0.113.200", nets)
    assert ips.allowed("::ffff:203.0.113.9", nets)          # IPv4 seen through an IPv6 socket
    assert ips.allowed("2001:db8:0:1::5", nets)
    assert not ips.allowed("203.0.114.1", nets)
    assert not ips.allowed(None, nets) and not ips.allowed("garbage", nets)
    assert not ips.allowed("203.0.113.1", [])                # no allowlist: nobody


def _req(peer, real=None):
    headers = {"x-real-ip": real} if real else {}
    return SimpleNamespace(client=SimpleNamespace(host=peer), headers=headers)


def test_client_ip_trusts_the_forwarded_address_only_from_our_proxy():
    assert ips.client_ip(_req("172.18.0.5", "198.51.100.4")) == "198.51.100.4"   # via our nginx
    assert ips.client_ip(_req("198.51.100.9", "1.2.3.4")) == "198.51.100.9"      # direct: header ignored
    assert ips.client_ip(_req("172.18.0.5")) == "172.18.0.5"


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


def test_key_alert_email_names_the_key_and_says_what_to_do():
    from app.modules.notifications.templates import api_key_alert, render
    e = api_key_alert("Jane Doe", "Acme", "created", "Shop backend", "jane@acme.co.ke", "12 Dec 2026, 10:00 EAT",
                      ["203.0.113.7/32"], "https://app.kitomailer.com/email-api")
    html, text = render(e)
    assert e.subject == "Security alert: new API key on Acme"
    assert "Shop backend" in text and "203.0.113.7/32" in text and "revoke the key" in text
    assert "https://app.kitomailer.com/email-api" in html
    changed = api_key_alert(None, "Acme", "ips_changed", "Shop", "x@y.z", "now", [], "https://a")
    assert "addresses changed" in changed.subject
