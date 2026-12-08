import re

from app.core.errors import AppError

_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


def normalize_domain(raw: str, platform_domain: str) -> str:
    """Lowercase, IDNA (punycode) for international names, label and length checks."""
    name = raw.strip().rstrip(".").lower()
    name = re.sub(r"^(https?://)?(www\.)?", "", name).split("/")[0]
    try:
        name = name.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise AppError("This is not a valid domain name.") from exc
    labels = name.split(".")
    if len(name) > 253 or len(labels) < 2 or not all(_LABEL.match(lbl) for lbl in labels):
        raise AppError("This is not a valid domain name.", {"field": "name"})
    if labels[-1].isdigit():
        raise AppError("Use a domain name, not an IP address.", {"field": "name"})
    p = platform_domain.lower()
    if name == p or name.endswith("." + p):
        raise AppError("This domain belongs to the platform.", {"field": "name"})
    return name
