"""Fixed window rate limiter on Redis. Use for login, register, public setup endpoints."""

import redis.asyncio as aioredis

from app.config import settings
from app.core.errors import RateLimited

_redis: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def hit(bucket: str, limit: int, window_seconds: int) -> None:
    r = get_redis()
    key = f"rl:{bucket}"
    count = await r.incr(key)
    if count == 1:
        await r.expire(key, window_seconds)
    if count > limit:
        raise RateLimited("Too many attempts. Please wait and try again.")
