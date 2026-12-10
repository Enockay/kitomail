"""Merge the platform's DMARC report address into a customer's existing DMARC record.

A domain may have only one DMARC record. When the customer already has one (often from another sender
such as Brevo or Google), we keep their policy and tags and only add our address to rua, so both keep
receiving reports. Several DMARC records (an invalid state) are merged into one.
"""


def is_dmarc(value: str) -> bool:
    return value.strip().strip('"').lower().replace(" ", "").startswith("v=dmarc1")


def _tags(value: str) -> list[tuple[str, str]]:
    out = []
    for part in value.strip().strip('"').split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out.append((k.strip().lower(), v.strip()))
    return out


def _rua(value: str) -> list[str]:
    for k, v in _tags(value):
        if k == "rua":
            return [u.strip() for u in v.split(",") if u.strip()]
    return []


def merge_dmarc(existing: list[str], desired: str) -> str:
    """One DMARC value: the first existing record's tags (or ours if there is none), with every rua
    address from all existing records plus ours, in order and without duplicates."""
    base = _tags(existing[0]) if existing else _tags(desired)
    addresses: list[str] = []
    for v in [*existing, desired]:
        for a in _rua(v):
            if a.lower() not in (x.lower() for x in addresses):
                addresses.append(a)

    tags = [(k, v) for k, v in base if k != "rua"]
    if addresses:
        # rua goes right after p= (or after v= when p= is missing), the usual reading order.
        at = next((i + 1 for i, (k, _) in enumerate(tags) if k == "p"), 1)
        tags.insert(at, ("rua", ",".join(addresses)))
    return "; ".join(f"{'v' if k == 'v' else k}={'DMARC1' if k == 'v' else v}" for k, v in tags)
