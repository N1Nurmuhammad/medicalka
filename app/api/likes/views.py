"""Like endpoints: like / unlike a post.

Liking is allowed for any authenticated user (incl. unverified, per TZ 1.4).
Rules: a user cannot like their own post, and only once per post.
"""

import uuid

from fastapi import Depends, HTTPException, status

from ...database.models import Like, User
from ...database.repo import BaseRepo, get_repo
from ..auth.deps import get_current_user
from .router import router as likes_router


@likes_router.post(
    "/{post_id}/like", status_code=status.HTTP_201_CREATED, summary="Like a post"
)
async def like_post(
    post_id: uuid.UUID,
    user: User = Depends(get_current_user),
    repo: BaseRepo = Depends(get_repo),
) -> dict:
    post = await repo.posts.get(post_id)
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    if post.author_id == user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot like your own post",
        )
    if await repo.likes.get(user.id, post_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Already liked"
        )
    repo.likes.add(Like(user_id=user.id, post_id=post_id))
    await repo.commit()
    return {"liked": True}


@likes_router.delete(
    "/{post_id}/like", status_code=status.HTTP_204_NO_CONTENT, summary="Unlike a post"
)
async def unlike_post(
    post_id: uuid.UUID,
    user: User = Depends(get_current_user),
    repo: BaseRepo = Depends(get_repo),
) -> None:
    like = await repo.likes.get(user.id, post_id)
    if like is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Like not found"
        )
    await repo.likes.delete(like)
    await repo.commit()
