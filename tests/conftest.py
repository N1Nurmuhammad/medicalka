"""Test fixtures: an isolated in-memory SQLite DB + an httpx client wired to
the app via dependency overrides. No Postgres or broker needed to run tests.
"""

import os

import pytest_asyncio
from fastapi import HTTPException, status
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

# Point config at a throwaway DB before app modules import it.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "test-secret")

from app.config import LOGIN_MAX_ATTEMPTS  # noqa: E402
from app.database.models import Base  # noqa: E402
from app.database.repo import BaseRepo, get_repo  # noqa: E402
from app.main import app  # noqa: E402
from app.services.ratelimit import get_rate_limiter  # noqa: E402
from app.services.token_store import get_token_denylist  # noqa: E402


class FakeRateLimiter:
    """In-memory stand-in for the Redis-backed RateLimiter (same async API).

    Replicates the lockout policy (lock after LOGIN_MAX_ATTEMPTS failures,
    cleared on success); TTL-based window/lockout expiry is Redis' job and isn't
    exercised here. Lets the limiter be tested without a running Redis.
    """

    def __init__(self) -> None:
        self._failures: dict[str, int] = {}
        self._locked: set[str] = set()

    async def check(self, key: str) -> None:
        if key in self._locked:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Try again later.",
                headers={"Retry-After": "60"},
            )

    async def record_failure(self, key: str) -> None:
        self._failures[key] = self._failures.get(key, 0) + 1
        if self._failures[key] >= LOGIN_MAX_ATTEMPTS:
            self._locked.add(key)
            self._failures.pop(key, None)

    async def record_success(self, key: str) -> None:
        self._failures.pop(key, None)
        self._locked.discard(key)

    def reset(self) -> None:
        self._failures.clear()
        self._locked.clear()


class FakeTokenDenylist:
    """In-memory stand-in for the Redis-backed TokenDenylist (same async API).

    TTL isn't simulated (it's Redis' job); covers revoke / is_revoked and the
    per-user token-version counter used by logout-everywhere.
    """

    def __init__(self) -> None:
        self._revoked: set[str] = set()
        self._versions: dict[str, int] = {}

    async def revoke(self, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds > 0:
            self._revoked.add(jti)

    async def is_revoked(self, jti: str) -> bool:
        return jti in self._revoked

    async def user_token_version(self, user_id) -> int:
        return self._versions.get(str(user_id), 0)

    async def bump_user_token_version(self, user_id) -> int:
        self._versions[str(user_id)] = self._versions.get(str(user_id), 0) + 1
        return self._versions[str(user_id)]

    def reset(self) -> None:
        self._revoked.clear()
        self._versions.clear()


fake_rate_limiter = FakeRateLimiter()
fake_token_denylist = FakeTokenDenylist()


@pytest_asyncio.fixture
async def client():
    # fresh rate-limit / denylist state per test so they don't interfere
    fake_rate_limiter.reset()
    fake_token_denylist.reset()
    # One shared in-memory engine for the test (StaticPool keeps a single conn).
    from sqlalchemy.pool import StaticPool

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_repo():
        async with sessionmaker() as session:
            yield BaseRepo(session)

    app.dependency_overrides[get_repo] = override_get_repo
    app.dependency_overrides[get_rate_limiter] = lambda: fake_rate_limiter
    app.dependency_overrides[get_token_denylist] = lambda: fake_token_denylist

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await engine.dispose()


def register_payload(**overrides) -> dict:
    payload = {
        "email": "alice@example.com",
        "username": "alice",
        "full_name": "Alice Example",
        "password": "supersecret123",
    }
    payload.update(overrides)
    return payload


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def register(client, **overrides) -> dict:
    resp = await client.post(
        "/api/v1/auth/register", json=register_payload(**overrides)
    )
    return resp.json()


async def login(client, email="alice@example.com", password="supersecret123") -> str:
    resp = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    return resp.json()["access_token"]


async def verified_user(client, **overrides):
    """Register + verify + login. Returns (user_dict, access_token)."""
    body = await register(client, **overrides)
    await client.get(
        "/api/v1/auth/verify-email", params={"token": body["verification_token"]}
    )
    token = await login(client, overrides.get("email", "alice@example.com"))
    return body["user"], token


async def repo_from(client):
    """Yield a BaseRepo bound to the test session (for service-level tests)."""
    from app.database.repo import get_repo

    gen = client._transport.app.dependency_overrides[get_repo]()
    repo = await gen.__anext__()
    return repo, gen
