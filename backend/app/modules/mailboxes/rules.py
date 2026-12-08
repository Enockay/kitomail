"""Pure validation for mailbox input. No I/O, unit tested."""

import re
import secrets
import string

from app.core.errors import AppError

_LOCAL = re.compile(r"^[a-z0-9](?:[a-z0-9._+-]{0,62}[a-z0-9])?$")
MIN_PASSWORD = 10
_COMMON = {"password12", "1234567890", "qwertyuiop", "password123", "welcome123", "kitomail123"}


def normalize_local_part(raw: str) -> str:
    lp = raw.strip().lower()
    if not _LOCAL.match(lp) or ".." in lp:
        raise AppError("Use letters, numbers, dots, dashes or underscores, starting and ending with a "
                       "letter or number.", {"field": "local_part"})
    return lp


def check_password(password: str, local_part: str, domain: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise AppError(f"Use at least {MIN_PASSWORD} characters.", {"field": "password"})
    if len(password) > 200:
        raise AppError("The password is too long.", {"field": "password"})
    lower = password.lower()
    if lower in _COMMON or (len(local_part) >= 3 and local_part in lower) or domain.split(".")[0] in lower:
        raise AppError("The password is too easy to guess. Avoid the address and common words.",
                       {"field": "password"})
    classes = sum(any(c in group for c in password) for group in
                  (string.ascii_lowercase, string.ascii_uppercase, string.digits, string.punctuation))
    if classes < 2:
        raise AppError("Mix at least two of: lowercase, uppercase, numbers, symbols.", {"field": "password"})


def generate_password(length: int = 16) -> str:
    """Readable, phone friendly: no look-alike characters."""
    alphabet = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        if any(c.isdigit() for c in pw) and any(c.isupper() for c in pw) and any(c.islower() for c in pw):
            return pw


def check_quota(quota_mb: int, plan_max_mb: int) -> None:
    if quota_mb < 100:
        raise AppError("The smallest mailbox is 100 MB.", {"field": "quota_mb"})
    if quota_mb > plan_max_mb:
        raise AppError(f"Your plan allows up to {plan_max_mb} MB per mailbox.", {"field": "quota_mb"})
