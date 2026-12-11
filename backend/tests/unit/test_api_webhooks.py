import hashlib
import hmac

import pytest

from app.modules.notifications.templates import api_sending_paused, render
from app.modules.transactional import tracking, webhooks
from app.workers.tasks.transactional import _xtext


@pytest.mark.parametrize("url", [
    "http://hooks.example.com/x", "https://127.0.0.1/x", "https://10.0.0.5/x", "https://169.254.169.254/latest",
    "https://[::1]/x", "https://localhost/x", "https://api.internal/x", "https://user:pw@hooks.example.com/x",
    "https://intranet/x", "ftp://hooks.example.com", "https://hooks.example.com:99999/x",
])
def test_unsafe_webhook_urls_are_refused_before_any_lookup(url):
    with pytest.raises(webhooks.UnsafeUrl):
        webhooks.check_url(url)


def test_public_urls_pass_the_shape_check():
    assert webhooks.check_url(" https://hooks.example.com/kito?x=1 ") == "https://hooks.example.com/kito?x=1"
    assert webhooks.check_url("https://8.8.8.8:8443/h") == "https://8.8.8.8:8443/h"


def test_private_dns_answers_are_refused(monkeypatch):
    monkeypatch.setattr(webhooks.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.1.2.3", 443))])
    with pytest.raises(webhooks.UnsafeUrl, match="public"):
        webhooks.public_address("rebind.example.com", 443)


def test_signature_matches_documented_scheme():
    body = b'{"type":"email.delivered"}'
    header = webhooks.sign("whsec_abc", body, at=1765000000)
    t, v1 = (p.split("=", 1)[1] for p in header.split(","))
    assert t == "1765000000"
    assert v1 == hmac.new(b"whsec_abc", b"1765000000." + body, hashlib.sha256).hexdigest()
    assert webhooks.new_secret().startswith("whsec_")


@pytest.mark.parametrize("sent, bounced, complained, paused", [
    (40, 30, 0, False),      # too few to judge
    (100, 10, 0, False),     # exactly 10% is allowed
    (100, 11, 0, True),
    (1000, 0, 2, False),     # complaints need at least 3
    (1000, 0, 6, True),      # 0.6% > 0.5%
    (1000, 0, 4, False),
])
def test_pause_thresholds(sent, bounced, complained, paused):
    assert (tracking.pause_reason(sent, bounced, complained) is not None) == paused


def test_xtext_encodes_plus_and_equals():
    assert _xtext("a+b=c@example.com") == "a+2Bb+3Dc@example.com"


def test_paused_email_explains_and_links():
    e = api_sending_paused("Jane Doe", "Acme", "12 of 63 recipients bounced.", "https://app.kitomailer.com/email-api")
    html, text = render(e)
    assert "Acme" in e.subject and "12 of 63" in text and "mailboxes send and receive as normal" in text
