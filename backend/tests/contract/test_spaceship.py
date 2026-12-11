"""SpaceshipProvider against Spaceship's recorded API shape (fixtures/spaceship_list_records.json is a
real GET of kitomailer.com, 2026-12-10). Fails when our mapping drifts from what Spaceship returns."""

import json
from pathlib import Path

import httpx
import pytest
import respx

from app.core.errors import ProviderAuthError, ProviderError, ProviderTransientError
from app.modules.dns.planner import matches
from app.modules.dns.providers.base import DnsRecordData
from app.modules.dns.providers.spaceship import SpaceshipProvider
from app.modules.dns.records import PlatformDns, build_desired

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "spaceship_list_records.json").read_text())
BASE = SpaceshipProvider.BASE
DOMAIN = "kitomailer.com"


@pytest.fixture
def api():
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


@pytest.fixture
def provider():
    return SpaceshipProvider("key", "secret", client=httpx.Client(base_url=BASE))


def test_list_records_reads_every_type_in_the_real_response(api, provider):
    api.get(f"/dns/records/{DOMAIN}").respond(200, json=FIXTURE)
    records = provider.list_records(DOMAIN)
    assert len(records) == FIXTURE["total"]
    assert DnsRecordData("MX", "@", "mail.kitomailer.com", 3600, priority=10) in records
    assert DnsRecordData("A", "mail", "194.163.164.189", 3600) in records
    assert DnsRecordData("SRV", "_imaps._tcp", "mail.kitomailer.com", 3600, priority=0, weight=1, port=993) in records
    dkim = next(r for r in records if r.host == "kito1._domainkey")
    assert dkim.type == "TXT" and dkim.value.startswith("v=DKIM1;") and len(dkim.value) > 255


def test_records_spaceship_manages_itself_are_marked(api, provider):
    # As Spaceship returns a domain with Spacemail switched on (seen on a real account).
    api.get(f"/dns/records/{DOMAIN}").respond(200, json={"total": 3, "items": [
        {"exchange": "mx1.spacemail.com", "preference": 0, "name": "@", "type": "MX", "ttl": 300,
         "group": {"type": "product"}},
        {"value": "v=spf1 include:spf.spacemail.com ~all", "name": "@", "type": "TXT", "ttl": 300,
         "group": {"type": "product"}},
        {"exchange": "mail.kitomailer.com", "preference": 10, "name": "@", "type": "MX", "ttl": 3600,
         "group": {"type": "custom"}},
    ]})
    mx1, spf, ours = provider.list_records(DOMAIN)
    assert mx1.managed_by == "Spacemail" and spf.managed_by == "Spacemail"
    assert ours.managed_by is None


def test_list_records_pages_through_results(api, provider):
    first = {"items": [{"type": "A", "name": f"h{i}", "address": "1.2.3.4", "ttl": 60} for i in range(100)],
             "total": 101}
    second = {"items": [{"type": "A", "name": "last", "address": "1.2.3.4", "ttl": 60}], "total": 101}
    route = api.get(f"/dns/records/{DOMAIN}")
    route.side_effect = [httpx.Response(200, json=first), httpx.Response(200, json=second)]
    assert len(provider.list_records(DOMAIN)) == 101
    assert [c.request.url.params["skip"] for c in route.calls] == ["0", "100"]


def test_every_record_round_trips_through_the_api_shape(provider):
    for item in FIXTURE["items"]:
        rec = provider._from_api(item)
        out = provider._to_api(rec)
        expected = {k: v for k, v in item.items() if k != "group"}
        assert out == expected, item


def test_upsert_sends_the_platform_records_in_spaceship_shape(api, provider):
    route = api.put(f"/dns/records/{DOMAIN}").respond(204)
    desired = [d.record for d in build_desired(verification_token="tok", dkim_selector="kito1",
                                               dkim_public_txt="v=DKIM1; k=rsa; p=AAAA",
                                               platform=PlatformDns("kitomailer.com", "mail.kitomailer.com"))]
    provider.upsert_records(DOMAIN, desired)
    body = json.loads(route.calls[0].request.content)
    assert body["force"] is False
    by_type = {}
    for item in body["items"]:
        by_type.setdefault(item["type"], []).append(item)
    assert {"type": "MX", "name": "@", "exchange": "mail.kitomailer.com", "preference": 10, "ttl": 3600} \
        in by_type["MX"]
    srv = {i["service"]: i for i in by_type["SRV"]}
    assert srv["_imaps"] == {"type": "SRV", "name": "@", "service": "_imaps", "protocol": "_tcp", "priority": 0,
                             "weight": 1, "port": 993, "target": "mail.kitomailer.com", "ttl": 3600}
    assert all(60 <= i["ttl"] <= 3600 for i in body["items"])


def test_records_read_back_match_what_the_planner_wants(api, provider):
    """What we write, read back through _from_api, must count as 'already there' for the planner."""
    desired = [d.record for d in build_desired(verification_token="tok", dkim_selector="kito1",
                                               dkim_public_txt="v=DKIM1; k=rsa; p=AAAA",
                                               platform=PlatformDns("kitomailer.com", "mail.kitomailer.com"))]
    for d in desired:
        back = provider._from_api({**provider._to_api(d), "group": {"type": "custom"}})
        assert matches(d, back), d


def test_delete_sends_a_bare_list_without_ttl(api, provider):
    route = api.delete(f"/dns/records/{DOMAIN}").respond(204)
    provider.delete_records(DOMAIN, [DnsRecordData("MX", "@", "old.example.net", 3600, priority=5)])
    assert json.loads(route.calls[0].request.content) == [
        {"type": "MX", "name": "@", "exchange": "old.example.net", "preference": 5}]


@pytest.mark.parametrize(("status", "error"), [(401, ProviderAuthError), (403, ProviderAuthError),
                                               (429, ProviderTransientError), (503, ProviderTransientError),
                                               (404, ProviderError), (422, ProviderError)])
def test_status_codes_map_to_retry_or_user_errors(api, provider, status, error):
    body = {"detail": "Validation failed", "data": [{"field": "items[0].name", "details": "Invalid host"}]}
    api.get(f"/dns/records/{DOMAIN}").respond(status, json=body)
    with pytest.raises(error) as exc:
        provider.verify_access(DOMAIN)
    if status == 422:
        assert "items[0].name: Invalid host" in str(exc.value)


def test_refuses_to_write_types_it_only_reads(provider):
    with pytest.raises(ProviderError):
        provider._to_api(DnsRecordData("NS", "@", "ns1.example.net"))
    with pytest.raises(ProviderError):
        provider._to_api(DnsRecordData("SRV", "imaps.tcp", "mail.example.net", port=993))
