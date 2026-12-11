"""CpanelProvider against the UAPI DNS::parse_zone / DNS::mass_edit_zone shapes."""

import base64
import json

import httpx
import pytest
import respx

from app.core.errors import ProviderAuthError, ProviderError, ProviderTransientError
from app.modules.dns.providers.base import DnsRecordData
from app.modules.dns.providers.cpanel import CpanelProvider

BASE = "https://cp.example.net:2083/execute"
ZONE = "acme.co.ke"


def b(s: str) -> str:
    return base64.b64encode(s.encode()).decode()


def rec(i, rtype, dname, data, ttl=14400):
    return {"type": "record", "line_index": i, "record_type": rtype, "ttl": ttl,
            "dname_b64": b(dname), "data_b64": [b(x) for x in data]}


DKIM = "v=DKIM1; k=rsa; p=" + "A" * 380
ZONE_LINES = [
    {"type": "comment", "line_index": 0, "text_b64": b("; cPanel zone")},
    {"type": "control", "line_index": 1, "text_b64": b("$TTL 14400")},
    rec(2, "SOA", "acme.co.ke.", ["ns1.host.net.", "admin.host.net.", "2026121101",
                                        "3600", "1800", "1209600", "86400"]),
    rec(3, "NS", "acme.co.ke.", ["ns1.host.net."]),
    rec(4, "A", "acme.co.ke.", ["203.0.113.7"]),
    rec(5, "MX", "acme.co.ke.", ["0", "acme.co.ke."]),
    rec(6, "CNAME", "www", ["acme.co.ke."]),
    rec(7, "TXT", "kito1._domainkey.acme.co.ke.", [DKIM[:255], DKIM[255:]]),
    rec(8, "SRV", "_imaps._tcp", ["0", "1", "993", "mail.kitomailer.com."]),
]


def ok(data):
    return {"status": 1, "errors": None, "messages": None, "metadata": {}, "data": data}


@pytest.fixture
def api():
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


@pytest.fixture
def provider():
    return CpanelProvider("cp.example.net", "acme", "T" * 32, client=httpx.Client(base_url=BASE))


def test_reads_records_relative_and_joins_txt(api, provider):
    api.get("/DNS/parse_zone").respond(200, json=ok(ZONE_LINES))
    records = provider.list_records(ZONE)
    assert DnsRecordData("A", "@", "203.0.113.7", 14400) in records
    assert DnsRecordData("MX", "@", "acme.co.ke", 14400, priority=0) in records
    assert DnsRecordData("CNAME", "www", "acme.co.ke", 14400) in records
    assert DnsRecordData("TXT", "kito1._domainkey", DKIM, 14400) in records
    assert DnsRecordData("SRV", "_imaps._tcp", "mail.kitomailer.com", 14400, priority=0, weight=1, port=993) in records
    assert not any(r.type == "SOA" for r in records)


def test_envelope_wrapped_in_result_is_accepted(api, provider):
    api.get("/DNS/parse_zone").respond(200, json={"result": ok(ZONE_LINES)})
    assert len(provider.list_records(ZONE)) == 6


def test_upsert_adds_only_missing_records_with_current_serial(api, provider):
    api.get("/DNS/parse_zone").respond(200, json=ok(ZONE_LINES))
    edit = api.get("/DNS/mass_edit_zone").respond(200, json=ok({"new_serial": "2026121102"}))
    provider.upsert_records(ZONE, [
        DnsRecordData("A", "@", "203.0.113.7", 3600),                      # already there
        DnsRecordData("MX", "@", "mail.kitomailer.com", 3600, priority=10),
        DnsRecordData("TXT", "kito2._domainkey", DKIM, 3600),
    ])
    params = edit.calls.last.request.url.params
    assert params["zone"] == ZONE and params["serial"] == "2026121101"
    adds = [json.loads(a) for a in params.get_list("add")]
    assert adds[0] == {"dname": "acme.co.ke.", "ttl": 3600, "record_type": "MX", "data": ["10", "mail.kitomailer.com."]}
    assert adds[1]["dname"] == "kito2._domainkey.acme.co.ke."
    assert all(len(c.encode()) <= 255 for c in adds[1]["data"]) and "".join(adds[1]["data"]) == DKIM
    assert params.get_list("remove") == []


def test_upsert_with_nothing_new_makes_no_edit(api, provider):
    api.get("/DNS/parse_zone").respond(200, json=ok(ZONE_LINES))
    edit = api.get("/DNS/mass_edit_zone").respond(200, json=ok({}))
    provider.upsert_records(ZONE, [DnsRecordData("CNAME", "www", "acme.co.ke", 300)])
    assert not edit.called


def test_delete_removes_matching_lines_only(api, provider):
    api.get("/DNS/parse_zone").respond(200, json=ok(ZONE_LINES))
    edit = api.get("/DNS/mass_edit_zone").respond(200, json=ok({}))
    provider.delete_records(ZONE, [DnsRecordData("MX", "@", "acme.co.ke", 1, priority=0),
                                   DnsRecordData("TXT", "kito1._domainkey", DKIM, 1),
                                   DnsRecordData("A", "gone", "1.1.1.1", 1)])
    assert edit.calls.last.request.url.params.get_list("remove") == ["5", "7"]


def test_sends_cpanel_token_header(monkeypatch):
    monkeypatch.setattr("app.modules.dns.providers.cpanel.ensure_public", lambda host, port: None)
    p = CpanelProvider("cp.example.net", "acme", "SECRET-TOKEN-1234567890")
    assert p.c.headers["Authorization"] == "cpanel acme:SECRET-TOKEN-1234567890"


@pytest.mark.parametrize("status,exc", [(401, ProviderAuthError), (403, ProviderAuthError),
                                        (503, ProviderTransientError), (429, ProviderTransientError),
                                        (404, ProviderError)])
def test_http_errors_map(api, provider, status, exc):
    api.get("/DNS/parse_zone").respond(status)
    with pytest.raises(exc):
        provider.verify_access(ZONE)


def test_feature_denied_is_auth_error(api, provider):
    api.get("/DNS/parse_zone").respond(200, json={"status": 0, "errors": ["Access denied: zoneedit feature"]})
    with pytest.raises(ProviderAuthError):
        provider.verify_access(ZONE)


def test_zone_not_hosted_is_plain_error(api, provider):
    api.get("/DNS/parse_zone").respond(200, json=ok([]))
    with pytest.raises(ProviderError, match="no SOA"):
        provider.verify_access(ZONE)


def test_non_json_answer_is_error(api, provider):
    api.get("/DNS/parse_zone").respond(200, text="<html>login</html>")
    with pytest.raises(ProviderError, match="did not answer like cPanel"):
        provider.verify_access(ZONE)


def test_private_host_is_refused_before_any_request():
    p = CpanelProvider("127.0.0.1", "acme", "T" * 32)
    with pytest.raises(ProviderError, match="public"):
        p.verify_access(ZONE)
