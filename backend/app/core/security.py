"""Password hashing (Argon2id), JWT access tokens, and hashing of opaque tokens and API keys."""

import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.config import settings
from app.core.errors import Unauthorized
from app.core.time import utcnow

_hasher = PasswordHasher()  # argon2id defaults
JWT_ALG = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_access_token(user_id: uuid.UUID, account_id: uuid.UUID | None, extra: dict[str, Any] | None = None) -> str:
    now = utcnow()
    claims: dict[str, Any] = {
        "sub": str(user_id),
        "acc": str(account_id) if account_id else None,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
        "typ": "access",
    }
    if extra:
        claims.update(extra)
    return jwt.encode(claims, settings.secret_key, algorithm=JWT_ALG)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=[JWT_ALG])
    except jwt.PyJWTError as exc:
        raise Unauthorized("Your session has expired. Please sign in again.") from exc
    if claims.get("typ") != "access":
        raise Unauthorized("Wrong token type.")
    return claims


def new_token(nbytes: int = 32) -> str:
    """Opaque token for refresh, email verification, invitations and setup links."""
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    """Only the SHA-256 of an opaque token is stored."""
    return hashlib.sha256(token.encode()).hexdigest()


def tokens_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)


API_KEY_PREFIX = "km_"


def new_api_key() -> tuple[str, str, str]:
    """Returns (full_key, display_prefix, key_hash). The full key is shown once."""
    raw = API_KEY_PREFIX + secrets.token_urlsafe(32)
    return raw, raw[:10], hash_token(raw)
