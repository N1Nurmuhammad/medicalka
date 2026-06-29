"""Post endpoints: list (paginate/search/filter), create, detail, edit, delete."""

import datetime as dt
import uuid

from fastapi import Depends, HTTPException, Query, status

from ...config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from ...database.models import Post, User
from ...database.repo import BaseRepo, get_repo
from ..auth.deps import require_verified
from ..common import Page
from ..utils import ensure_post_owner, post_to_out
from .router import router as posts_router
from .schemas import PostCreate, PostDetailOut, PostOut, PostUpdate


@posts_router.get("", response_model=Page[PostOut], summary="List posts")
async def list_posts(
    repo: BaseRepo = Depends(get_repo),
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    search: str | None = Query(None, description="Match title/content (LIKE)"),
    date_from: dt.datetime | None = Query(None),
    date_to: dt.datetime | None = Query(None),
) -> Page[PostOut]:
    posts, total = await repo.posts.list(
        limit=page_size,
        offset=(page - 1) * page_size,
        search=search,
        date_from=date_from,
        date_to=date_to,
    )
    return Page(
        items=[post_to_out(post, likes_count) for post, likes_count in posts],
        total=total,
        page=page,
        page_size=page_size,
    )


@posts_router.post(
    "",
    response_model=PostOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a post",
)
async def create_post(
    data: PostCreate,
    user: User = Depends(require_verified),
    repo: BaseRepo = Depends(get_repo),
) -> PostOut:
    post = Post(author_id=user.id, title=data.title, content=data.content)
    repo.posts.add(post)
    await repo.commit()
    await repo.refresh(post)
    return post_to_out(post, likes_count=0)  # brand-new post has no likes


@posts_router.get("/{post_id}", response_model=PostDetailOut, summary="Get a post")
async def get_post(
    post_id: uuid.UUID, repo: BaseRepo = Depends(get_repo)
) -> PostDetailOut:
    post = await repo.posts.get_with_comments(post_id)
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    detail = post_to_out(post, len(post.likes))  # likes eager-loaded for this post
    return PostDetailOut(
        **detail.model_dump(),
        comments=sorted(post.comments, key=lambda c: c.created_at),
    )


@posts_router.patch("/{post_id}", response_model=PostOut, summary="Edit a post")
async def update_post(
    post_id: uuid.UUID,
    data: PostUpdate,
    user: User = Depends(require_verified),
    repo: BaseRepo = Depends(get_repo),
) -> PostOut:
    post = await repo.posts.get_with_comments(post_id)
    ensure_post_owner(post, user, "post")
    likes_count = len(post.likes)  # capture while loaded (editing doesn't change it)
    if data.title is not None:
        post.title = data.title
    if data.content is not None:
        post.content = data.content
    await repo.commit()
    await repo.refresh(post)
    return post_to_out(post, likes_count)


@posts_router.delete(
    "/{post_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a post"
)
async def delete_post(
    post_id: uuid.UUID,
    user: User = Depends(require_verified),
    repo: BaseRepo = Depends(get_repo),
) -> None:
    post = await repo.posts.get(post_id)
    ensure_post_owner(post, user, "post")
    await repo.posts.delete(post)
    await repo.commit()
