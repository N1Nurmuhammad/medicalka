"""Login rate-limiting tests (bonus): repeated failures get locked out (429)."""

import pytest

from app.config import LOGIN_MAX_ATTEMPTS
from tests.conftest import register


@pytest.mark.asyncio
async def test_login_lockout_after_repeated_failures(client):
    await register(client)
    bad = {"email": "alice@example.com", "password": "wrongpassword"}

    # the first LOGIN_MAX_ATTEMPTS failures return 401...
    for _ in range(LOGIN_MAX_ATTEMPTS):
        resp = await client.post("/api/v1/auth/login", json=bad)
        assert resp.status_code == 401

    # ...the next attempt is locked out
    locked = await client.post("/api/v1/auth/login", json=bad)
    assert locked.status_code == 429
    assert "Retry-After" in locked.headers

    # even the correct password is blocked while locked
    good = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "supersecret123"},
    )
    assert good.status_code == 429


@pytest.mark.asyncio
async def test_successful_login_resets_failures(client):
    await register(client)
    # a few failures, below the threshold
    for _ in range(LOGIN_MAX_ATTEMPTS - 1):
        await client.post(
            "/api/v1/auth/login",
            json={"email": "alice@example.com", "password": "wrongpassword"},
        )
    # a success clears the counter
    ok = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "supersecret123"},
    )
    assert ok.status_code == 200
    # subsequent failures start counting from zero again (no immediate lockout)
    again = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert again.status_code == 401
