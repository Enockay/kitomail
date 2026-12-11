"""Compare what DNS returns with the desired record (section 11.5). Pure functions, no I/O."""

from .providers.base import DnsRecordData
from .spf import extract_includes, is_spf

REQUIRED_FOR_HEALTHY = ("mx", "spf", "dkim", "dmarc")
REQUIRED_FOR_BROKEN = ("mx", "dkim")


def _host(v: str) -> str:
    return v.strip().rstrip(".").lower()


def _txt(v: str) -> str:
    return " ".join(v.strip().strip('"').split())


def fqdn(host: str, domain: str) -> str:
    return domain if host == "@" else f"{host}.{domain}"


def evaluate(purpose: str, desired: DnsRecordData, answers: list[str]) -> tuple[str, str | None]:
    """Returns (observed_status, observed_value). Status is ok, missing or mismatch."""
    if not answers:
        return "missing", None
    shown = " | ".join(answers)[:2000]
    t = desired.type

    if t == "MX":
        want = (desired.priority or 0, _host(desired.value))
        got = [(int(a.split()[0]), _host(a.split()[1])) for a in answers if len(a.split()) == 2]
        # Senders try the lowest number first: another server at the same or a lower number gets the mail.
        rivals = [g for g in got if g[1] != want[1] and g[0] <= want[0]]
        return ("ok" if want in got and not rivals else "mismatch"), shown
    if t == "CNAME":
        return ("ok" if _host(answers[0]) == _host(desired.value) else "mismatch"), shown
    if t == "SRV":
        want_srv = (desired.priority, desired.weight, desired.port, _host(desired.value))
        got_srv = []
        for a in answers:
            p = a.split()
            if len(p) == 4:
                got_srv.append((int(p[0]), int(p[1]), int(p[2]), _host(p[3])))
        return ("ok" if want_srv in got_srv else "mismatch"), shown
    if t == "TXT":
        if purpose == "spf":
            spfs = [a for a in answers if is_spf(_txt(a))]
            if not spfs:
                return "missing", shown
            if len(spfs) > 1:
                return "mismatch", shown
            needed = set(extract_includes(_txt(desired.value)))
            have = set(extract_includes(_txt(spfs[0])))
            return ("ok" if needed <= have else "mismatch"), _txt(spfs[0])
        if purpose == "dmarc":
            # The customer may tighten the policy; any single DMARC record counts as present.
            dmarcs = [a for a in answers if _txt(a).lower().startswith("v=dmarc1")]
            return ("ok" if len(dmarcs) == 1 else "mismatch" if dmarcs else "missing"), shown
        want_txt = _txt(desired.value).replace(" ", "")
        return ("ok" if any(_txt(a).replace(" ", "") == want_txt for a in answers) else "mismatch"), shown
    return ("ok" if any(_host(a) == _host(desired.value) for a in answers) else "mismatch"), shown


def domain_health(status_by_purpose: dict[str, str]) -> str:
    if any(status_by_purpose.get(p) != "ok" for p in REQUIRED_FOR_BROKEN):
        return "broken"
    if any(status_by_purpose.get(p) != "ok" for p in REQUIRED_FOR_HEALTHY):
        return "degraded"
    if any(s != "ok" for s in status_by_purpose.values()):
        return "degraded"
    return "healthy"


def ready_to_activate(status_by_purpose: dict[str, str], manual: bool) -> bool:
    needed = REQUIRED_FOR_HEALTHY + (("verify",) if manual else ())
    return all(status_by_purpose.get(p) == "ok" for p in needed)
