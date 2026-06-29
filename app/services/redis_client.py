"""Shared async Redis client.

One connection pool for the process, reused by every Redis-backed service (the
login rate limiter and the JWT denylist). `from_url` is lazy — no connection is
opened at import time, so importing this is safe without a running Redis.
"""

from redis.asyncio import Redis

from ..config import REDIS_URL

redis_client: Redis = Redis.from_url(REDIS_URL, decode_responses=True)
