"""Refresh-token rotation and logout/revocation (Redis denylist, faked in tests)."""

import pytest

from tests.conftest import auth_header, register


async def _verify_and_login(client, **over) -> dict:
    body = await register(client, **over)
    await client.get(
        "/api/v1/auth/verify-email", params={"token": body["verification_token"]}
    )
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": over.get("email", "alice@example.com"),
            "password": "supersecret123",
        },
    )
    return resp.json()


@pytest.mark.asyncio
async def test_login_returns_token_pair(client):
    tokens = await _verify_and_login(client)
    assert tokens["access_token"] and tokens["refresh_token"]
    assert tokens["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_refresh_rotates_and_revokes_old(client):
    tokens = await _verify_and_login(client)
    r = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert r.status_code == 200
    new = r.json()
    assert new["refresh_token"] and new["refresh_token"] != tokens["refresh_token"]

    # the new access token works
    me = await client.get("/api/v1/auth/me", headers=auth_header(new["access_token"]))
    assert me.status_code == 200

    # reusing the old (now-rotated) refresh token is rejected
    reuse = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert reuse.status_code == 401


@pytest.mark.asyncio
async def test_refresh_rejects_access_token(client):
    tokens = await _verify_and_login(client)
    r = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]}
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_refresh_invalid_token(client):
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-jwt"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_access_token(client):
    tokens = await _verify_and_login(client)
    access = tokens["access_token"]
    assert (
        await client.get("/api/v1/auth/me", headers=auth_header(access))
    ).status_code == 200

    out = await client.post("/api/v1/auth/logout", headers=auth_header(access))
    assert out.status_code == 204

    # the revoked access token no longer authenticates
    assert (
        await client.get("/api/v1/auth/me", headers=auth_header(access))
    ).status_code == 401


@pytest.mark.asyncio
async def test_logout_can_revoke_refresh_too(client):
    tokens = await _verify_and_login(client)
    out = await client.post(
        "/api/v1/auth/logout",
        headers=auth_header(tokens["access_token"]),
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert out.status_code == 204

    reuse = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert reuse.status_code == 401


@pytest.mark.asyncio
async def test_logout_all_revokes_every_token(client):
    tokens = await _verify_and_login(client)
    access, refresh = tokens["access_token"], tokens["refresh_token"]
    assert (
        await client.get("/api/v1/auth/me", headers=auth_header(access))
    ).status_code == 200

    out = await client.post("/api/v1/auth/logout-all", headers=auth_header(access))
    assert out.status_code == 204

    # both the old access AND refresh tokens are now invalid
    assert (
        await client.get("/api/v1/auth/me", headers=auth_header(access))
    ).status_code == 401
    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    ).status_code == 401

    # a fresh login still works (new tokens carry the bumped version)
    fresh = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "alice@example.com", "password": "supersecret123"},
        )
    ).json()
    assert (
        await client.get("/api/v1/auth/me", headers=auth_header(fresh["access_token"]))
    ).status_code == 200
