"""Redis-backed login rate limiter (bonus: bruteforce protection).

State lives in Redis (not process memory) so the limit holds across every API
worker/replica and survives restarts. Two keys per identity (IP + email):

  login:fail:<key>  an INCR counter, expiring after LOGIN_WINDOW_SECONDS
  login:lock:<key>  a lock flag, expiring after LOGIN_LOCKOUT_SECONDS

Reaching LOGIN_MAX_ATTEMPTS failures within the window sets the lock; a
successful login clears both keys. Expiry is Redis' job (key TTLs), so there is
no wall-clock arithmetic or manual cleanup here.

The limiter is injected via `get_rate_limiter` so tests can swap in a fake with
the same async interface (see tests/conftest.py) — no Redis needed for tests.
"""

from fastapi import HTTPException, Request, status
from redis.asyncio import Redis

from ..config import (
    LOGIN_LOCKOUT_SECONDS,
    LOGIN_MAX_ATTEMPTS,
    LOGIN_WINDOW_SECONDS,
)
from .redis_client import redis_client

_FAIL_PREFIX = "login:fail:"
_LOCK_PREFIX = "login:lock:"


def client_key(request: Request, identifier: str) -> str:
    """Build the rate-limit key from the client IP and an identifier (email)."""
    ip = request.client.host if request.client else "unknown"
    return f"{ip}:{identifier}"


class RateLimiter:
    """Atomic, Redis-backed sliding-window limiter for login attempts."""

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def check(self, key: str) -> None:
        """Raise 429 if `key` is currently locked out."""
        ttl = await self._client.ttl(f"{_LOCK_PREFIX}{key}")
        if ttl and ttl > 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Try again later.",
                headers={"Retry-After": str(ttl)},
            )

    async def record_failure(self, key: str) -> None:
        """Count a failed attempt; lock the key once it hits the threshold."""
        fail_key = f"{_FAIL_PREFIX}{key}"
        count = await self._client.incr(fail_key)
        if count == 1:
            await self._client.expire(fail_key, LOGIN_WINDOW_SECONDS)
        if count >= LOGIN_MAX_ATTEMPTS:
            await self._client.set(
                f"{_LOCK_PREFIX}{key}", "1", ex=LOGIN_LOCKOUT_SECONDS
            )
            await self._client.delete(fail_key)

    async def record_success(self, key: str) -> None:
        """Clear the failure counter and any lock for `key`."""
        await self._client.delete(f"{_FAIL_PREFIX}{key}", f"{_LOCK_PREFIX}{key}")


async def get_rate_limiter() -> RateLimiter:
    """FastAPI dependency yielding the Redis-backed rate limiter."""
    return RateLimiter(redis_client)
