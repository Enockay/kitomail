import pytest

from app.core.errors import AppError
from app.modules.dns.checks import domain_health, evaluate, ready_to_activate
from app.modules.dns.providers.base import DnsRecordData as R
from app.modules.domains.validation import normalize_domain


def test_mx_ok_with_trailing_dot():
    assert evaluate("mx", R("MX", "@", "mail.kitomail.com", priority=10), ["10 mail.kitomail.com."])[0] == "ok"


def test_mx_wrong_priority():
    assert evaluate("mx", R("MX", "@", "mail.kitomail.com", priority=10), ["20 mail.kitomail.com."])[0] == "mismatch"


def test_mx_with_a_preferred_rival_is_mismatch():
    ours = R("MX", "@", "mail.kitomail.com", priority=10)
    assert evaluate("mx", ours, ["0 mx1.spacemail.com.", "10 mail.kitomail.com."])[0] == "mismatch"
    assert evaluate("mx", ours, ["10 mx1.other.com.", "10 mail.kitomail.com."])[0] == "mismatch"
    assert evaluate("mx", ours, ["10 mail.kitomail.com.", "20 backup.other.com."])[0] == "ok"


def test_missing():
    assert evaluate("dkim", R("TXT", "kito1._domainkey", "v=DKIM1; p=x"), []) == ("missing", None)


def test_spf_merged_record_counts_as_ok():
    d = R("TXT", "@", "v=spf1 include:_spf.kitomail.com ~all")
    answers = ["v=spf1 include:_spf.google.com include:_spf.kitomail.com -all", "google-site-verification=x"]
    assert evaluate("spf", d, answers)[0] == "ok"


def test_two_spf_records_is_mismatch():
    d = R("TXT", "@", "v=spf1 include:_spf.kitomail.com ~all")
    assert evaluate("spf", d, ["v=spf1 include:_spf.kitomail.com ~all", "v=spf1 a ~all"])[0] == "mismatch"


def test_dmarc_custom_policy_is_ok():
    d = R("TXT", "_dmarc", "v=DMARC1; p=none; rua=mailto:dmarc@kitomail.com; fo=1")
    assert evaluate("dmarc", d, ["v=DMARC1; p=reject"])[0] == "ok"


def test_dkim_split_whitespace_ok():
    d = R("TXT", "kito1._domainkey", "v=DKIM1; k=rsa; p=ABCDEF")
    assert evaluate("dkim", d, ["v=DKIM1; k=rsa; p=ABC DEF"])[0] == "ok"


def test_srv():
    d = R("SRV", "_imaps._tcp", "mail.kitomail.com", priority=0, weight=1, port=993)
    assert evaluate("srv_imaps", d, ["0 1 993 mail.kitomail.com."])[0] == "ok"


def test_health_and_activation():
    ok = dict.fromkeys(("mx", "spf", "dkim", "dmarc", "verify", "autoconfig"), "ok")
    assert domain_health(ok) == "healthy"
    assert domain_health({**ok, "autoconfig": "missing"}) == "degraded"
    assert domain_health({**ok, "dkim": "mismatch"}) == "broken"
    assert ready_to_activate(ok, manual=True)
    assert not ready_to_activate({**ok, "verify": "missing"}, manual=True)
    assert ready_to_activate({**ok, "verify": "missing"}, manual=False)


@pytest.mark.parametrize("raw,expected", [
    ("Example.COM", "example.com"),
    ("https://www.example.co.ke/", "example.co.ke"),
    ("bücher.de", "xn--bcher-kva.de"),
])
def test_normalize_domain(raw, expected):
    assert normalize_domain(raw, "kitomail.com") == expected


@pytest.mark.parametrize("raw", ["localhost", "-bad.com", "a..com", "kitomail.com", "x.kitomail.com", "1.2.3.4"])
def test_normalize_domain_rejects(raw):
    with pytest.raises(AppError):
        normalize_domain(raw, "kitomail.com")
