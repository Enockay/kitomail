from functools import lru_cache
from pathlib import Path

import redis

from app.config import settings
from app.core.errors import ProviderError

from .base import MailEngine
from .dkim_keys import DkimKeyStore
from .fake import FakeEngine, RedisStore
from .models import MailServer
from .postfix import PostfixSqlEngine


@lru_cache
def _fake() -> FakeEngine:
    # Shared through Redis so every worker process sees the same fake mail server.
    return FakeEngine(RedisStore(redis.Redis.from_url(settings.redis_url)))


@lru_cache
def _postfix() -> PostfixSqlEngine:
    # One mail node for now: its database role and DKIM folder come from the environment.
    if not settings.engine_admin_url:
        raise ProviderError("ENGINE_ADMIN_URL is not set: the platform cannot reach the mail database")
    return PostfixSqlEngine(settings.engine_admin_url, DkimKeyStore(Path(settings.dkim_keys_dir)),
                            schema=settings.mail_schema)


def for_server(server: MailServer) -> MailEngine:
    if server.engine_kind == "fake":
        return _fake()
    if server.engine_kind == "postfix":
        return _postfix()
    raise NotImplementedError(
        f"Engine '{server.engine_kind}' adapter is written after the phase 0 spike (section 2)")
