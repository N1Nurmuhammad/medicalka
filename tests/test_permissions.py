"""Bonus tests (TZ 2): access control, likes rules, email verification +
cleanup of stale unverified users."""

import datetime as dt

import pytest

from tests.conftest import register_payload


async def _register(client, **over):
    resp = await client.post("/api/v1/auth/register", json=register_payload(**over))
    return resp.json()


async def _login(client, email, password="supersecret123"):
    resp = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    return resp.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


async def _verified_user(client, **over):
    body = await _register(client, **over)
    await client.get(
        "/api/v1/auth/verify-email", params={"token": body["verification_token"]}
    )
    token = await _login(client, over.get("email", "alice@example.com"))
    return body["user"], token


@pytest.mark.asyncio
async def test_unverified_cannot_create_post(client):
    await _register(client)
    token = await _login(client, "alice@example.com")
    resp = await client.post(
        "/api/v1/posts",
        json={"title": "hello world", "content": "x"},
        headers=_auth(token),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_verified_can_create_post(client):
    _, token = await _verified_user(client)
    resp = await client.post(
        "/api/v1/posts",
        json={"title": "hello world", "content": "x"},
        headers=_auth(token),
    )
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_cannot_edit_others_post(client):
    _, alice = await _verified_user(client)
    created = await client.post(
        "/api/v1/posts",
        json={"title": "alice post", "content": "x"},
        headers=_auth(alice),
    )
    post_id = created.json()["id"]

    _, bob = await _verified_user(client, email="bob@example.com", username="bob")
    resp = await client.patch(
        f"/api/v1/posts/{post_id}", json={"title": "hijacked title"}, headers=_auth(bob)
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_cannot_like_own_post(client):
    _, alice = await _verified_user(client)
    created = await client.post(
        "/api/v1/posts",
        json={"title": "alice post", "content": "x"},
        headers=_auth(alice),
    )
    post_id = created.json()["id"]
    resp = await client.post(f"/api/v1/posts/{post_id}/like", headers=_auth(alice))
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_cannot_like_twice(client):
    _, alice = await _verified_user(client)
    created = await client.post(
        "/api/v1/posts",
        json={"title": "alice post", "content": "x"},
        headers=_auth(alice),
    )
    post_id = created.json()["id"]

    _, bob = await _verified_user(client, email="bob@example.com", username="bob")
    first = await client.post(f"/api/v1/posts/{post_id}/like", headers=_auth(bob))
    assert first.status_code == 201
    second = await client.post(f"/api/v1/posts/{post_id}/like", headers=_auth(bob))
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_verify_email_flow(client):
    body = await _register(client)
    assert body["user"]["is_verified"] is False
    resp = await client.get(
        "/api/v1/auth/verify-email", params={"token": body["verification_token"]}
    )
    assert resp.status_code == 200 and resp.json()["verified"] is True

    token = await _login(client, "alice@example.com")
    me = await client.get("/api/v1/auth/me", headers=_auth(token))
    assert me.json()["is_verified"] is True


@pytest.mark.asyncio
async def test_verify_email_bad_token(client):
    resp = await client.get("/api/v1/auth/verify-email", params={"token": "nope"})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_cleanup_deletes_stale_unverified(client):
    """Directly exercise the cleanup service against the test session."""
    from app.database.models import User
    from app.database.repo import BaseRepo, get_repo
    from app.services.cleanup import delete_stale_unverified_users

    # grab the overridden repo factory the client is using
    gen = client._transport.app.dependency_overrides[get_repo]()
    repo: BaseRepo = await gen.__anext__()

    old = dt.datetime.now(dt.UTC) - dt.timedelta(hours=72)
    repo.users.add(
        User(
            email="stale@example.com",
            username="stale",
            full_name="Stale User",
            password_hash="x",
            is_verified=False,
            created_at=old,
        )
    )
    repo.users.add(
        User(
            email="fresh@example.com",
            username="fresh",
            full_name="Fresh User",
            password_hash="x",
            is_verified=False,
        )
    )
    await repo.commit()

    deleted = await delete_stale_unverified_users(repo, ttl_hours=48)
    assert deleted == 1
    assert await repo.users.get_by_email("stale@example.com") is None
    assert await repo.users.get_by_email("fresh@example.com") is not None
    await gen.aclose()
