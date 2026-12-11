"""Spaceship DNS adapter (section 10.1).

Checked against the live API and its OpenAPI spec on 2026-12-10 (fixtures in tests/contract/fixtures):
- Fields per type: A/AAAA address, CNAME cname, MX exchange + preference, TXT value,
  SRV service + protocol + name + priority/weight/port/target, ALIAS aliasName, NS nameserver.
- SRV names are split: _imaps._tcp.<name> is {service: "_imaps", protocol: "_tcp", name: "@" or <name>}.
- TXT values up to 65535 characters are accepted as one value (a 2048 bit DKIM key needs no splitting).
- TTL must be 60 to 3600 seconds. Deleting a record that is already gone succeeds (204).
- Spaceship does NOT refuse conflicting records, even with force=false: it accepted a CNAME next to
  an A record at the same name. Conflict checks must happen in the planner, before anything is sent.
- Limits: 300 requests per 300 seconds per user and domain; at most 500 records per call.
"""

import httpx

from app.core.errors import ProviderAuthError, ProviderError, ProviderTransientError

from .base import DnsProvider, DnsRecordData


class SpaceshipProvider(DnsProvider):
    name = "spaceship"
    BASE = "https://spaceship.dev/api/v1"
    BATCH = 50

    def __init__(self, api_key: str, api_secret: str, client: httpx.Client | None = None):
        self.c = client or httpx.Client(base_url=self.BASE, timeout=20,
                                        headers={"X-API-Key": api_key, "X-API-Secret": api_secret})

    def _check(self, r: httpx.Response) -> None:
        if r.status_code in (401, 403):
            raise ProviderAuthError("Spaceship rejected the API key. Check that it has DNS permissions.")
        if r.status_code == 429 or r.status_code >= 500:
            raise ProviderTransientError(f"Spaceship {r.status_code}")
        if r.status_code == 404:
            raise ProviderError("Spaceship does not know this domain in the connected account, "
                                "or its DNS is not hosted on Spaceship nameservers.")
        if r.status_code >= 400:
            raise ProviderError(f"Spaceship refused the change ({r.status_code}): {self._detail(r)}")

    @staticmethod
    def _detail(r: httpx.Response) -> str:
        """Spaceship errors are application/problem+json; keep the human readable part."""
        try:
            body = r.json()
        except ValueError:
            return r.text[:200]
        detail = body.get("detail") or body.get("title") or ""
        fields = [f"{d.get('field')}: {d.get('details') or d.get('message')}" for d in body.get("data") or []
                  if isinstance(d, dict)]
        return "; ".join([detail, *fields]).strip("; ")[:300] or r.text[:200]

    def verify_access(self, domain: str) -> None:
        self._check(self.c.get(f"/dns/records/{domain}", params={"take": 1, "skip": 0}))

    def list_records(self, domain: str) -> list[DnsRecordData]:
        out: list[DnsRecordData] = []
        skip, take = 0, 100
        while True:
            r = self.c.get(f"/dns/records/{domain}", params={"take": take, "skip": skip})
            self._check(r)
            items = r.json().get("items", [])
            out += [self._from_api(i) for i in items]
            if len(items) < take:
                return out
            skip += take

    def upsert_records(self, domain: str, records: list[DnsRecordData]) -> None:
        for i in range(0, len(records), self.BATCH):
            r = self.c.put(f"/dns/records/{domain}",
                           json={"force": False, "items": [self._to_api(x) for x in records[i:i + self.BATCH]]})
            self._check(r)

    def delete_records(self, domain: str, records: list[DnsRecordData]) -> None:
        for i in range(0, len(records), self.BATCH):
            r = self.c.request("DELETE", f"/dns/records/{domain}",
                               json=[self._to_api(x, with_ttl=False) for x in records[i:i + self.BATCH]])
            self._check(r)

    # ---- Mapping between our DTO and Spaceship JSON.
    # Value field for types the platform reads but never writes (shown in plans, used for conflicts).
    _VALUE_FIELD = {"A": "address", "AAAA": "address", "CNAME": "cname", "TXT": "value", "ALIAS": "aliasName",
                    "NS": "nameserver", "PTR": "pointer", "CAA": "value", "HTTPS": "targetName",
                    "SVCB": "targetName", "TLSA": "associationData"}
    _WRITABLE = {"A", "AAAA", "CNAME", "TXT", "MX", "SRV"}

    def _from_api(self, i: dict) -> DnsRecordData:
        rtype, name, ttl = i["type"].upper(), i.get("name") or "@", i.get("ttl") or 3600
        # Records Spaceship adds for its own products (Spacemail and others) are group "product".
        managed = None if (i.get("group") or {}).get("type", "custom") == "custom" else self._product_name(i)
        if rtype == "MX":
            return DnsRecordData("MX", name, i["exchange"], ttl, priority=i.get("preference"), managed_by=managed)
        if rtype == "SRV":
            host = f"{i['service']}.{i['protocol']}" + ("" if name == "@" else f".{name}")
            return DnsRecordData("SRV", host, i["target"], ttl, priority=i.get("priority"),
                                 weight=i.get("weight"), port=i.get("port"), managed_by=managed)
        if rtype == "CAA":
            return DnsRecordData("CAA", name, f'{i.get("flag", 0)} {i.get("tag", "")} "{i.get("value", "")}"', ttl)
        return DnsRecordData(rtype, name, str(i.get(self._VALUE_FIELD.get(rtype, "value"), "")), ttl,
                             managed_by=managed)

    @staticmethod
    def _product_name(i: dict) -> str:
        text = " ".join(str(v) for v in i.values()).lower()
        return "Spacemail" if "spacemail" in text else "Spaceship"

    def _to_api(self, r: DnsRecordData, with_ttl: bool = True) -> dict:
        rtype = r.type.upper()
        if rtype not in self._WRITABLE:
            raise ProviderError(f"The platform does not write {rtype} records")
        item: dict = {"type": rtype, "name": r.host or "@"}
        if rtype in ("A", "AAAA"):
            item["address"] = r.value
        elif rtype == "CNAME":
            item["cname"] = r.value.rstrip(".")
        elif rtype == "TXT":
            item["value"] = r.value
        elif rtype == "MX":
            item.update(exchange=r.value.rstrip("."), preference=r.priority or 0)
        elif rtype == "SRV":
            service, protocol, rest = self._split_srv_host(r.host)
            item.update(name=rest, service=service, protocol=protocol, priority=r.priority or 0,
                        weight=r.weight or 0, port=r.port, target=r.value.rstrip("."))
        if with_ttl:
            item["ttl"] = min(max(r.ttl, 60), 3600)
        return item

    @staticmethod
    def _split_srv_host(host: str) -> tuple[str, str, str]:
        """"_imaps._tcp" -> ("_imaps", "_tcp", "@"); "_sip._udp.voice" -> ("_sip", "_udp", "voice")."""
        parts = host.split(".")
        if len(parts) < 2 or not parts[0].startswith("_") or not parts[1].startswith("_"):
            raise ProviderError(f"SRV host must start with _service._protocol: {host!r}")
        return parts[0], parts[1], ".".join(parts[2:]) or "@"
