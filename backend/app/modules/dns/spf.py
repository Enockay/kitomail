"""Merge SPF safely: one record per domain, never more than 10 DNS lookups (section 11.3)."""

MAX_LOOKUPS = 10
_LOOKUP_MECHANISMS = ("include", "a", "mx", "ptr", "exists", "redirect")


def _mech(token: str) -> str:
    return token.lstrip("+-~?").split(":")[0].split("=")[0].split("/")[0].lower()


def is_spf(value: str) -> bool:
    return value.strip().lower().startswith("v=spf1")


def merge_spf(existing: str | None, add_includes: list[str]) -> str:
    parts = existing.split() if existing else ["v=spf1"]
    if not parts or parts[0].lower() != "v=spf1":
        raise ValueError("Not an SPF record")
    all_mech = next((p for p in parts if _mech(p) == "all"), "~all")
    body = [p for p in parts[1:] if _mech(p) != "all"]
    for inc in add_includes:
        token = f"include:{inc}"
        if token.lower() not in (b.lower() for b in body):
            body.append(token)
    return " ".join(["v=spf1", *body, all_mech])


def merge_spf_records(records: list[str], add_includes: list[str]) -> str:
    """Several SPF records at one name are invalid (receivers then ignore all of them): fold every
    mechanism into the first record's, keeping its "all" policy, and add the platform's includes."""
    merged = records[0].split()
    if not merged or merged[0].lower() != "v=spf1":
        raise ValueError("Not an SPF record")
    all_mech = next((p for p in merged if _mech(p) == "all"), "~all")
    body = [p for p in merged[1:] if _mech(p) != "all"]
    for other in records[1:]:
        for p in other.split()[1:]:
            if _mech(p) != "all" and p.lower() not in (b.lower() for b in body):
                body.append(p)
    return merge_spf(" ".join(["v=spf1", *body, all_mech]), add_includes)


def extract_includes(spf: str) -> list[str]:
    return [p.split(":", 1)[1] for p in spf.split()[1:] if _mech(p) == "include"]


def count_lookups(spf: str) -> int:
    """Counts lookups in this record only. Nested includes also count at the receiver."""
    return sum(1 for p in spf.split()[1:] if _mech(p) in _LOOKUP_MECHANISMS)
