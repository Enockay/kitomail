from functools import lru_cache

import redis

from app.config import settings

from .base import MailEngine
from .fake import FakeEngine, RedisStore
from .models import MailServer


@lru_cache
def _fake() -> FakeEngine:
    # Shared through Redis so every worker process sees the same fake mail server.
    return FakeEngine(RedisStore(redis.Redis.from_url(settings.redis_url)))


def for_server(server: MailServer) -> MailEngine:
    if server.engine_kind == "fake":
        return _fake()
    raise NotImplementedError(
        f"Engine '{server.engine_kind}' adapter is written after the phase 0 spike (section 2)")
