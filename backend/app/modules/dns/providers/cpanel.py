"""cPanel adapter: the Zone Editor of any cPanel host (hosting.com, Truehost, HostPinnacle ...), through UAPI.

- Auth: an API token made in cPanel (Security > Manage API Tokens), sent as
  "Authorization: cpanel <username>:<token>" to https://<host>:2083/execute/<Module>/<function>.
- Reading: DNS/parse_zone?zone=<domain> returns the zone line by line. Names and values are base64
  (dname_b64, data_b64); records have type "record", a record_type and a 0-based line_index.
  The SOA's third data item is the zone serial.
- Writing: DNS/mass_edit_zone?zone=&serial=&add=<json>&add=...&remove=<line_index>... in one call. The serial
  must be the zone's current one, so every write reads the zone first.
- TXT data is a list of character-strings of at most 255 bytes; long DKIM keys are split here and joined on read.
- UAPI over /execute returns the envelope {status, errors, data, ...} (some versions wrap it in "result").
"""

import base64
import json
from typing import Any

import httpx

from app.core.errors import ProviderAuthError, ProviderError, ProviderTransientError

from .base import DnsProvider, DnsRecordData
from .netsafe import ensure_public, normalize_host

PORT = 2083
TXT_CHUNK = 255
_WRITABLE = {"A", "AAAA", "CNAME", "TXT", "MX", "SRV"}
_AUTH_WORDS = ("access denied", "permission", "feature", "not authorized", "token")


def _b64(s: str) -> str:
    return base64.b64decode(s).decode("utf-8", errors="replace")


def _dot(name: str) -> str:
    return name.rstrip(".") + "."


class CpanelProvider(DnsProvider):
    name = "cpanel"

    def __init__(self, host: str, username: str, token: str, client: httpx.Client | None = None):
        self.host = normalize_host(host)
        self._checked = client is not None   # address check runs on first use, inside the callers' error handling
        self.c = client or httpx.Client(
            base_url=f"https://{self.host}:{PORT}/execute", timeout=30, follow_redirects=False,
            headers={"Authorization": f"cpanel {username.strip()}:{token.strip()}"})

    # ---- transport

    def _call(self, fn: str, params: Any) -> Any:
        if not self._checked:
            ensure_public(self.host, PORT)
            self._checked = True
        try:
            r = self.c.get(f"/DNS/{fn}", params=params)
        except httpx.ConnectError as exc:
            if "ssl" in str(exc).lower() or "certificate" in str(exc).lower():
                raise ProviderError(f"{self.host} did not present a valid certificate on port {PORT}. "
                                    "Use the server name your host gives for cPanel.") from exc
            raise ProviderError(f"Could not reach cPanel at {self.host}:{PORT}. Check the address.") from exc
        except httpx.TimeoutException as exc:
            raise ProviderTransientError(f"cPanel at {self.host} timed out") from exc
        if r.status_code in (401, 403):
            raise ProviderAuthError("cPanel rejected the username or API token.")
        if r.status_code == 429 or r.status_code >= 500:
            raise ProviderTransientError(f"cPanel {r.status_code}")
        if r.status_code != 200:
            raise ProviderError(f"cPanel answered {r.status_code}. Check the address is your cPanel server.")
        try:
            body = r.json()
        except ValueError as exc:
            raise ProviderError("That address did not answer like cPanel. Check the server name.") from exc
        res = body.get("result", body) if isinstance(body, dict) else {}
        if res.get("status") != 1:
            msg = "; ".join(str(e) for e in (res.get("errors") or [])) or "unknown error"
            low = msg.lower()
            if any(w in low for w in _AUTH_WORDS):
                raise ProviderAuthError(f"cPanel refused: {msg[:200]}. The account needs the Zone Editor feature.")
            raise ProviderError(f"cPanel refused the request: {msg[:300]}")
        return res.get("data")

    # ---- zone reading

    def _zone(self, domain: str) -> tuple[int, list[tuple[int, DnsRecordData]]]:
        """(serial, [(line_index, record)]) for every record line."""
        zone = domain.lower().rstrip(".")
        serial = None
        out: list[tuple[int, DnsRecordData]] = []
        for e in self._call("parse_zone", {"zone": zone}) or []:
            if e.get("type") != "record":
                continue
            rtype = str(e.get("record_type", "")).upper()
            data = [_b64(x) for x in e.get("data_b64") or []]
            if rtype == "SOA":
                if len(data) >= 3 and data[2].strip().isdigit():
                    serial = int(data[2])
                continue
            host = self._relative(_b64(e.get("dname_b64", "")), zone)
            rec = self._from_data(rtype, host, data, int(e.get("ttl") or 14400), zone)
            if rec is not None:
                out.append((int(e["line_index"]), rec))
        if serial is None:
            raise ProviderError(f"cPanel returned no SOA record for {zone}; it may not host this domain's DNS.")
        return serial, out

    @staticmethod
    def _relative(dname: str, zone: str) -> str:
        if dname.endswith("."):
            fq = dname[:-1].lower()
        elif dname in ("", "@"):
            fq = zone
        else:
            fq = f"{dname}.{zone}".lower()
        if fq == zone:
            return "@"
        return fq[: -len(zone) - 1] if fq.endswith("." + zone) else fq

    @staticmethod
    def _target(value: str, zone: str) -> str:
        """Zone-file targets are absolute with a dot, or relative to the zone."""
        v = value.strip()
        if v.endswith("."):
            return v[:-1].lower()
        return zone if v in ("", "@") else f"{v}.{zone}".lower()

    def _from_data(self, rtype: str, host: str, d: list[str], ttl: int, zone: str) -> DnsRecordData | None:
        try:
            if rtype in ("A", "AAAA"):
                return DnsRecordData(rtype, host, d[0], ttl)
            if rtype == "CNAME":
                return DnsRecordData(rtype, host, self._target(d[0], zone), ttl)
            if rtype == "MX":
                return DnsRecordData(rtype, host, self._target(d[1], zone), ttl, priority=int(d[0]))
            if rtype == "TXT":
                return DnsRecordData(rtype, host, "".join(d), ttl)
            if rtype == "SRV":
                return DnsRecordData(rtype, host, self._target(d[3], zone), ttl,
                                     priority=int(d[0]), weight=int(d[1]), port=int(d[2]))
            if rtype == "CAA" and len(d) >= 3:
                return DnsRecordData(rtype, host, f'{d[0]} {d[1]} "{d[2]}"', ttl)
            return DnsRecordData(rtype, host, " ".join(d), ttl)
        except (IndexError, ValueError):
            return None   # a line we cannot read is left alone, never rewritten

    # ---- matching and writing

    @staticmethod
    def _key(r: DnsRecordData) -> tuple:
        value = r.value if r.type.upper() == "TXT" else r.value.rstrip(".").lower()
        return (r.type.upper(), (r.host or "@").lower(), value, r.priority if r.type.upper() in ("MX", "SRV") else None,
                r.weight if r.type.upper() == "SRV" else None, r.port if r.type.upper() == "SRV" else None)

    def _to_add(self, r: DnsRecordData, zone: str) -> str:
        rtype = r.type.upper()
        if rtype not in _WRITABLE:
            raise ProviderError(f"The platform does not write {rtype} records")
        host = r.host or "@"
        dname = _dot(zone if host == "@" else f"{host}.{zone}")
        if rtype in ("A", "AAAA"):
            data = [r.value]
        elif rtype == "CNAME":
            data = [_dot(r.value)]
        elif rtype == "MX":
            data = [str(r.priority or 0), _dot(r.value)]
        elif rtype == "TXT":
            raw = r.value.encode()
            data = [raw[i:i + TXT_CHUNK].decode() for i in range(0, len(raw), TXT_CHUNK)] or [""]
        else:  # SRV
            data = [str(r.priority or 0), str(r.weight or 0), str(r.port or 0), _dot(r.value)]
        return json.dumps({"dname": dname, "ttl": max(int(r.ttl), 60), "record_type": rtype, "data": data})

    def _edit(self, zone: str, serial: int, add: list[str], remove: list[int]) -> None:
        if not add and not remove:
            return
        params: list[tuple[str, str | int]] = [("zone", zone), ("serial", serial)]
        params += [("add", a) for a in add] + [("remove", i) for i in sorted(remove)]
        self._call("mass_edit_zone", params)

    # ---- DnsProvider

    def verify_access(self, domain: str) -> None:
        self._zone(domain)

    def list_records(self, domain: str) -> list[DnsRecordData]:
        return [r for _, r in self._zone(domain)[1]]

    def upsert_records(self, domain: str, records: list[DnsRecordData]) -> None:
        zone = domain.lower().rstrip(".")
        serial, current = self._zone(zone)
        have = {self._key(r) for _, r in current}
        self._edit(zone, serial, [self._to_add(r, zone) for r in records if self._key(r) not in have], [])

    def delete_records(self, domain: str, records: list[DnsRecordData]) -> None:
        zone = domain.lower().rstrip(".")
        serial, current = self._zone(zone)
        gone = {self._key(r) for r in records}
        # A record that is already gone is not an error, as with Spaceship.
        self._edit(zone, serial, [], [i for i, r in current if self._key(r) in gone])
