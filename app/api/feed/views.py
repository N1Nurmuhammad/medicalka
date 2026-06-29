"""Aggregated feed endpoint (TZ 1.5): users with their posts + likes.

Paginated by user. Returns a structure like:
    [{"username": "...", "posts": [{"id","title","content","likes":[uuid...]}]}]
"""

from fastapi import Depends, Query

from ...config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from ...database.repo import BaseRepo, get_repo
from ..common import Page
from .router import router as feed_router
from .schemas import FeedPostOut, FeedUserOut


@feed_router.get("/feed", response_model=Page[FeedUserOut], summary="Aggregated feed")
@feed_router.get("/all", response_model=Page[FeedUserOut], include_in_schema=False)
async def feed(
    repo: BaseRepo = Depends(get_repo),
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> Page[FeedUserOut]:
    users, total = await repo.feed.users_with_posts(
        limit=page_size, offset=(page - 1) * page_size
    )
    items = [
        FeedUserOut(
            username=u.username,
            posts=[
                FeedPostOut(
                    id=p.id,
                    title=p.title,
                    content=p.content,
                    likes=[like.user_id for like in p.likes],
                )
                for p in u.posts
            ],
        )
        for u in users
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)
