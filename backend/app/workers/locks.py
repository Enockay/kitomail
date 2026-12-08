"""Per-domain Redis lock so two jobs never edit the same zone at once (section 7.5)."""

from collections.abc import Iterator
from contextlib import contextmanager

import redis

from app.config import settings

_client: redis.Redis | None = None


def _redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(settings.redis_url)
    return _client


class LockBusy(Exception):
    pass


@contextmanager
def domain_lock(domain_id: str, timeout: int = 300, wait: float = 10) -> Iterator[None]:
    lock = _redis().lock(f"domain:{domain_id}", timeout=timeout, blocking_timeout=wait)
    if not lock.acquire():
        raise LockBusy(domain_id)
    try:
        yield
    finally:
        try:
            lock.release()
        except redis.exceptions.LockError:
            pass
