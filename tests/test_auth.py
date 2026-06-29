"""Auth tests (TZ 1.9): register (success + duplicates), login, protected
endpoint access with valid/invalid tokens."""

import pytest

from tests.conftest import register_payload


@pytest.mark.asyncio
async def test_register_success(client):
    resp = await client.post("/api/v1/auth/register", json=register_payload())
    assert resp.status_code == 201
    body = resp.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["is_verified"] is False
    assert "password" not in body["user"]
    assert body["verification_token"]  # returned since there's no real SMTP


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    await client.post("/api/v1/auth/register", json=register_payload())
    resp = await client.post(
        "/api/v1/auth/register", json=register_payload(username="alice2")
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_register_duplicate_username(client):
    await client.post("/api/v1/auth/register", json=register_payload())
    resp = await client.post(
        "/api/v1/auth/register", json=register_payload(email="other@example.com")
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_register_invalid_username(client):
    resp = await client.post(
        "/api/v1/auth/register",
        json=register_payload(username="ab"),  # too short
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client):
    await client.post("/api/v1/auth/register", json=register_payload())
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "supersecret123"},
    )
    assert resp.status_code == 200
    assert resp.json()["access_token"]


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post("/api/v1/auth/register", json=register_payload())
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_with_valid_token(client):
    await client.post("/api/v1/auth/register", json=register_payload())
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "supersecret123"},
    )
    token = login.json()["access_token"]
    resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["username"] == "alice"


@pytest.mark.asyncio
async def test_me_without_token(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_with_invalid_token(client):
    resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert resp.status_code == 401
