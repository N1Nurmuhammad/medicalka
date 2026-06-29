"""Post/feed tests: pagination, search, feed structure, and post-TTL cleanup."""

import datetime as dt

import pytest

from tests.conftest import auth_header, verified_user


@pytest.mark.asyncio
async def test_list_reports_likes_count(client):
    # likes_count comes from a SQL COUNT subquery (no Like rows loaded).
    _, alice = await verified_user(client)
    created = await client.post(
        "/api/v1/posts",
        json={"title": "popular post", "content": "x"},
        headers=auth_header(alice),
    )
    post_id = created.json()["id"]

    _, bob = await verified_user(client, email="bob@example.com", username="bob")
    await client.post(f"/api/v1/posts/{post_id}/like", headers=auth_header(bob))

    listing = await client.get("/api/v1/posts")
    item = next(p for p in listing.json()["items"] if p["id"] == post_id)
    assert item["likes_count"] == 1


@pytest.mark.asyncio
async def test_create_and_get_post_with_comment(client):
    _, token = await verified_user(client)
    created = await client.post(
        "/api/v1/posts",
        json={"title": "hello world", "content": "body"},
        headers=auth_header(token),
    )
    post_id = created.json()["id"]
    await client.post(
        f"/api/v1/posts/{post_id}/comments",
        json={"content": "nice"},
        headers=auth_header(token),
    )
    detail = await client.get(f"/api/v1/posts/{post_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert len(body["comments"]) == 1
    assert body["comments"][0]["content"] == "nice"


@pytest.mark.asyncio
async def test_list_pagination_and_search(client):
    _, token = await verified_user(client)
    for i in range(3):
        await client.post(
            "/api/v1/posts",
            json={"title": f"title number {i}", "content": f"content {i}"},
            headers=auth_header(token),
        )
    # custom page size
    page = await client.get("/api/v1/posts", params={"page": 1, "page_size": 2})
    body = page.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["page_size"] == 2

    # search by content
    found = await client.get("/api/v1/posts", params={"search": "content 1"})
    assert found.json()["total"] == 1


@pytest.mark.asyncio
async def test_feed_structure(client):
    _, alice = await verified_user(client)
    created = await client.post(
        "/api/v1/posts",
        json={"title": "alice post", "content": "x"},
        headers=auth_header(alice),
    )
    post_id = created.json()["id"]

    bob_user, bob = await verified_user(client, email="bob@example.com", username="bob")
    await client.post(f"/api/v1/posts/{post_id}/like", headers=auth_header(bob))

    feed = await client.get("/api/v1/feed")
    assert feed.status_code == 200
    body = feed.json()
    alice_entry = next(u for u in body["items"] if u["username"] == "alice")
    assert alice_entry["posts"][0]["title"] == "alice post"
    assert alice_entry["posts"][0]["likes"] == [bob_user["id"]]


@pytest.mark.asyncio
async def test_post_ttl_cleanup_service(client):
    from app.database.models import Post
    from app.services.cleanup import delete_old_posts
    from tests.conftest import repo_from

    user, _ = await verified_user(client)
    repo, gen = await repo_from(client)
    import uuid

    old = dt.datetime.now(dt.UTC) - dt.timedelta(days=40)
    repo.posts.add(
        Post(
            author_id=uuid.UUID(user["id"]),
            title="ancient post",
            content="old",
            created_at=old,
        )
    )
    repo.posts.add(
        Post(author_id=uuid.UUID(user["id"]), title="fresh post", content="new")
    )
    await repo.commit()

    deleted = await delete_old_posts(repo, ttl_days=30)
    assert deleted == 1
    posts, total = await repo.posts.list(limit=10, offset=0)
    assert total == 1
    # list() now returns (post, likes_count) pairs
    post, likes_count = posts[0]
    assert post.title == "fresh post"
    assert likes_count == 0
    await gen.aclose()
