"""Redis-backed JWT denylist for logout / revocation.

JWTs are stateless, so a token is valid until it expires — there is no built-in
"log out". To support real revocation we store the `jti` (unique token id) of
any revoked token in Redis with a TTL equal to the token's remaining lifetime:
once the token would expire anyway, the key auto-evicts, so the denylist never
grows unbounded. `get_current_user` and `/auth/refresh` consult it on every call.

Injected via `get_token_denylist` so tests can swap in a fake (no Redis needed).
"""

from .redis_client import redis_client

_DENY_PREFIX = "jwt:denylist:"
_VER_PREFIX = "user:tokenver:"


class TokenDenylist:
    """Redis-backed JWT revocation — entirely in Redis, never the DB, so the
    per-request validation check costs no database round-trip.

    Two mechanisms:
      - per-token: a `jti` denylist (single-token logout), TTL = remaining life.
      - per-user: a `token_version` counter (logout-everywhere). Every token
        embeds the version it was minted at; bumping the counter invalidates all
        of a user's outstanding tokens at once.
    """

    def __init__(self, client) -> None:
        self._client = client

    # --- per-token (single logout) ---

    async def revoke(self, jti: str, ttl_seconds: int) -> None:
        """Revoke `jti` for `ttl_seconds` (its remaining lifetime)."""
        if ttl_seconds > 0:
            await self._client.set(f"{_DENY_PREFIX}{jti}", "1", ex=ttl_seconds)

    async def is_revoked(self, jti: str) -> bool:
        return await self._client.exists(f"{_DENY_PREFIX}{jti}") == 1

    # --- per-user (logout everywhere) ---

    async def user_token_version(self, user_id) -> int:
        """Current token version for a user (0 if never bumped)."""
        value = await self._client.get(f"{_VER_PREFIX}{user_id}")
        return int(value) if value is not None else 0

    async def bump_user_token_version(self, user_id) -> int:
        """Invalidate all of a user's outstanding tokens; returns new version."""
        return int(await self._client.incr(f"{_VER_PREFIX}{user_id}"))


async def get_token_denylist() -> TokenDenylist:
    """FastAPI dependency yielding the Redis-backed token revocation store."""
    return TokenDenylist(redis_client)
