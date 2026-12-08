"""Short-lived encrypted hand-off of a mailbox password from the API to a worker (section 12.4).

The password never touches the database, the outbox payload or the logs. It is encrypted with
CREDENTIALS_KEY, bound to its key name, stored in Redis with a TTL, and deleted when read.
"""

import redis
import redis.asyncio as aioredis

from app.config import settings
from app.core.crypto import decrypt, encrypt

TTL_SECONDS = 30 * 60

_async: aioredis.Redis | None = None
_sync: redis.Redis | None = None


def _ar() -> aioredis.Redis:
    global _async
    if _async is None:
        _async = aioredis.from_url(settings.redis_url)
    return _async


def _sr() -> redis.Redis:
    global _sync
    if _sync is None:
        _sync = redis.Redis.from_url(settings.redis_url)
    return _sync


def _key(name: str) -> str:
    return f"secret:{name}"


async def put(name: str, value: str, ttl: int = TTL_SECONDS) -> None:
    await _ar().set(_key(name), encrypt(value.encode(), name.encode()), ex=ttl)


def pop(name: str) -> str | None:
    """Worker side. Returns None when the entry expired or was already used."""
    blob = _sr().getdel(_key(name))
    return decrypt(blob, name.encode()).decode() if blob else None


def peek(name: str) -> str | None:
    """Read without deleting, so a failed engine call can be retried with the same password."""
    blob = _sr().get(_key(name))
    return decrypt(blob, name.encode()).decode() if blob else None


def delete(name: str) -> None:
    _sr().delete(_key(name))
