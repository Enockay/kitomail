import pytest

from app.core.errors import ProviderError
from app.modules.dns.providers import catalog
from app.modules.dns.providers.netsafe import ensure_public, normalize_host


@pytest.mark.parametrize("raw,host", [
    ("https://server123.hosting.com:2083/cpsess1/frontend", "server123.hosting.com"),
    ("  CP.Example.NET ", "cp.example.net"),
    ("user@cp.example.net", "cp.example.net"),
    ("203.0.113.9", "203.0.113.9"),
])
def test_normalize_host(raw, host):
    assert normalize_host(raw) == host


@pytest.mark.parametrize("raw", ["", "not a host", "[::1]", "a..b", "http://"])
def test_normalize_host_rejects(raw):
    with pytest.raises(ProviderError):
        normalize_host(raw)


@pytest.mark.parametrize("host", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "localhost"])
def test_private_addresses_are_refused(host):
    with pytest.raises(ProviderError):
        ensure_public(host, 2083)


def test_guess_provider_from_nameservers():
    assert catalog.guess_from_nameservers(["launch1.spaceship.net", "launch2.spaceship.net"]) == "spaceship"
    assert catalog.guess_from_nameservers(["ns1.truehost.cloud"]) == "cpanel"
    assert catalog.guess_from_nameservers(["ns1.unknown-dns.org"]) is None
    assert catalog.guess_from_nameservers([]) is None


def test_catalog_entries_have_fields():
    for p in catalog.CATALOG.values():
        assert p.fields and all(f.key and f.label for f in p.fields)
