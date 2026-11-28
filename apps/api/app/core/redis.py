import time

import redis.asyncio as redis

from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()

# Redis is only a cache, so it must never make a request hang or fail
SOCKET_TIMEOUT_SECONDS = 2
RETRY_COOLDOWN_SECONDS = 30

redis_client = None
_retry_after = 0.0


async def init_redis():
    global redis_client
    if redis_client:
        return
    client = None
    try:
        client = redis.from_url(
            settings.resolved_redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=SOCKET_TIMEOUT_SECONDS,
            socket_timeout=SOCKET_TIMEOUT_SECONDS,
            health_check_interval=30,
        )
        await client.ping()
        redis_client = client
        logger.info("Connected to Redis successfully.")
    except Exception as e:
        logger.warning(f"Failed to connect to Redis: {type(e).__name__}. Caching is paused.")
        if client:
            await client.aclose()
        mark_redis_unavailable()


def mark_redis_unavailable():
    """Skip Redis for a while so an outage does not add a timeout to every request."""
    global redis_client, _retry_after
    redis_client = None
    _retry_after = time.monotonic() + RETRY_COOLDOWN_SECONDS


async def get_redis_client():
    if not redis_client and time.monotonic() >= _retry_after:
        await init_redis()
    return redis_client


async def close_redis():
    global redis_client
    if redis_client:
        await redis_client.aclose()
        redis_client = None
