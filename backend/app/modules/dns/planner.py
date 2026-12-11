"""Compare desired records with the live zone and produce a reviewable change plan (section 11.4).

Nothing is written until the plan is approved. Unrelated records are never touched.
"""

from dataclasses import asdict, dataclass, field

from .dmarc import is_dmarc, merge_dmarc
from .providers.base import DnsRecordData
from .records import DesiredRecord
from .spf import MAX_LOOKUPS, count_lookups, extract_includes, is_spf, merge_spf_records

# TXT records that must be unique at their host, identified by their value prefix.
_SINGLETON_TXT_PREFIXES = ("v=dmarc1", "v=dkim1", "kitomail-verify=", "v=stsv1", "v=tlsrptv1")


@dataclass(frozen=True)
class PlanItem:
    action: str                     # create, update, delete, conflict
    type: str
    host: str
    before: str | None
    after: str | None
    reason: str
    destructive: bool = False
    purpose: str | None = None
    record: DnsRecordData | None = None   # full desired record for create/update
    # Records an update replaces. Providers keep several TXT values at one name, so writing the new
    # value is not enough: apply removes these once the new record is in place.
    replaces: list[DnsRecordData] = field(default_factory=list)

    def to_json(self) -> dict:
        d = asdict(self)
        return d


def _norm_host(v: str) -> str:
    return v.strip().rstrip(".").lower()


def _norm_txt(v: str) -> str:
    return v.strip().strip('"')


def matches(desired: DnsRecordData, current: DnsRecordData) -> bool:
    if desired.type != current.type or _norm_host(desired.host) != _norm_host(current.host):
        return False
    if desired.type == "TXT":
        return _norm_txt(desired.value) == _norm_txt(current.value)
    if _norm_host(desired.value) != _norm_host(current.value):
        return False
    if desired.type == "MX":
        return desired.priority == current.priority
    if desired.type == "SRV":
        return (desired.priority, desired.weight, desired.port) == (current.priority, current.weight, current.port)
    return True


def _txt_prefix(value: str) -> str | None:
    v = _norm_txt(value).lower()
    return next((p for p in _SINGLETON_TXT_PREFIXES if v.startswith(p)), None)


def plan_changes(desired: list[DesiredRecord], current: list[DnsRecordData]) -> list[PlanItem]:
    items: list[PlanItem] = []
    for dr in desired:
        d = dr.record
        host = _norm_host(d.host)
        at_host = [c for c in current if _norm_host(c.host) == host]
        same_type = [c for c in at_host if c.type == d.type]

        # A CNAME cannot coexist with other records at the same host.
        cname_clash = [c for c in at_host if (c.type == "CNAME") != (d.type == "CNAME")]
        if cname_clash and not any(matches(d, c) for c in same_type):
            items.append(PlanItem("conflict", d.type, d.host, cname_clash[0].value, d.value,
                                  f"A {cname_clash[0].type} record already exists at {d.host}; "
                                  "choose which one to keep.", purpose=dr.purpose, record=d))
            continue

        if dr.purpose == "spf":
            spfs = [c for c in same_type if is_spf(c.value)]
            if spfs:
                values = [_norm_txt(c.value) for c in spfs]
                before = " | ".join(values)
                merged = merge_spf_records(values, extract_includes(d.value))
                if count_lookups(merged) > MAX_LOOKUPS:
                    items.append(PlanItem("conflict", "TXT", d.host, before, merged,
                                          f"Merged SPF would need more than {MAX_LOOKUPS} DNS lookups.",
                                          purpose="spf"))
                elif len(spfs) > 1 or merged != values[0]:
                    reason = ("Several SPF records exist, and receivers ignore all of them when there is more than "
                              "one. They are merged into one record." if len(spfs) > 1 else
                              "Add the platform to your existing SPF record.")
                    items.append(PlanItem("update", "TXT", d.host, before, merged, reason, purpose="spf",
                                          record=DnsRecordData("TXT", d.host, merged, d.ttl), replaces=spfs))
                continue

        if dr.purpose == "dmarc":
            dmarcs = [c for c in same_type if is_dmarc(c.value)]
            if dmarcs:
                values = [_norm_txt(c.value) for c in dmarcs]
                merged = merge_dmarc(values, d.value)
                if len(dmarcs) > 1 or merged != values[0]:
                    reason = ("Several DMARC records exist; a domain may only have one. They are merged into one."
                              if len(dmarcs) > 1 else
                              "Keep your DMARC policy and also send reports to this platform.")
                    items.append(PlanItem("update", "TXT", d.host, " | ".join(values), merged, reason,
                                          purpose="dmarc", record=DnsRecordData("TXT", d.host, merged, d.ttl),
                                          replaces=dmarcs))
                continue

        if d.type == "MX":
            # Every other MX record takes mail away from this platform, even when ours is already there.
            for c in same_type:
                if matches(d, c):
                    continue
                if c.managed_by:
                    # The provider's API cannot remove these; while they stay, mail keeps going to them.
                    items.append(PlanItem("conflict", "MX", c.host, c.value, None,
                                          f"This record belongs to {c.managed_by}, an email service switched on "
                                          f"for this domain at your DNS provider, and only they can remove it. "
                                          f"Switch {c.managed_by} off for this domain, then rebuild the plan.",
                                          purpose="mx", record=c))
                    continue
                items.append(PlanItem("delete", "MX", c.host, c.value, None,
                                      "Old MX record. Incoming mail will move to this platform.",
                                      destructive=True, purpose="mx", record=c))
            if not any(matches(d, c) for c in same_type):
                items.append(PlanItem("create", d.type, d.host, None, d.value, "Missing record.",
                                      purpose=dr.purpose, record=d))
            continue

        if any(matches(d, c) for c in same_type):
            continue  # already correct

        if d.type == "TXT":
            prefix = _txt_prefix(d.value)
            old = [c for c in same_type if prefix and _txt_prefix(c.value) == prefix]
            if old:
                items.append(PlanItem("update", "TXT", d.host, _norm_txt(old[0].value), d.value,
                                      "Replace the existing value.", purpose=dr.purpose, record=d, replaces=old))
                continue
        elif d.type in ("CNAME", "SRV") and same_type:
            items.append(PlanItem("update", d.type, d.host, same_type[0].value, d.value,
                                  "Point to this platform.", purpose=dr.purpose, record=d, replaces=same_type))
            continue

        items.append(PlanItem("create", d.type, d.host, None, d.value, "Missing record.",
                              purpose=dr.purpose, record=d))
    return items


def has_blocking_conflicts(items: list[PlanItem]) -> bool:
    return any(i.action == "conflict" for i in items)


# Records only this platform uses. Putting them back as they should be cannot break anything else the
# customer runs, so a repair may rewrite them without asking. SPF, DMARC and old MX records are shared
# with the customer's other services and always wait for their approval.
PLATFORM_OWNED = frozenset({"verify", "dkim", "autoconfig", "autodiscover", "srv_imaps", "srv_submission"})


def auto_apply(items: list[PlanItem], repair: bool = False) -> bool:
    """Whether a plan may be applied without review. Additions always may. A repair (a record that was
    correct broke later) may also rewrite platform-owned records."""
    if not items or any(i.action in ("conflict", "delete") or i.destructive for i in items):
        return False
    if all(i.action == "create" for i in items):
        return True
    return repair and all(i.action == "create" or i.purpose in PLATFORM_OWNED for i in items)
