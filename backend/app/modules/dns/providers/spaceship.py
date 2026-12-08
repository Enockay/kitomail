"""Spaceship DNS adapter (section 10.1).

VERIFY before release (section 25.2): the JSON field names per record type in _from_api/_to_api,
TXT values over 255 characters, whether nameservers must be at Spaceship, rate limits and batch size.
Record real GET responses as contract test fixtures in tests/contract/fixtures/spaceship/.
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
        if r.status_code >= 400:
            raise ProviderError(f"Spaceship {r.status_code}: {r.text[:200]}")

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
        r = self.c.request("DELETE", f"/dns/records/{domain}", json=[self._to_api(x) for x in records])
        self._check(r)

    # ---- Mapping between our DTO and Spaceship JSON. Fill in from a real GET response (phase 0).
    def _from_api(self, i: dict) -> DnsRecordData:
        raise NotImplementedError("Map Spaceship record JSON after recording a real response")

    def _to_api(self, r: DnsRecordData) -> dict:
        raise NotImplementedError("Map to Spaceship record JSON after recording a real response")
