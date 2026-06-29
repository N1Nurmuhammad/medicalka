"""Comment endpoints: list, add, delete."""

import uuid

from fastapi import Depends, HTTPException, status

from ...database.models import Comment, User
from ...database.repo import BaseRepo, get_repo
from ..auth.deps import get_current_user, require_verified
from .router import router as comments_router
from .schemas import CommentCreate, CommentOut


@comments_router.get(
    "/{post_id}/comments", response_model=list[CommentOut], summary="List comments"
)
async def list_comments(
    post_id: uuid.UUID, repo: BaseRepo = Depends(get_repo)
) -> list[Comment]:
    post = await repo.posts.get_with_comments(post_id)
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    return sorted(post.comments, key=lambda c: c.created_at)


@comments_router.post(
    "/{post_id}/comments",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a comment",
)
async def add_comment(
    post_id: uuid.UUID,
    data: CommentCreate,
    user: User = Depends(require_verified),
    repo: BaseRepo = Depends(get_repo),
) -> Comment:
    post = await repo.posts.get(post_id)
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    comment = Comment(post_id=post_id, author_id=user.id, content=data.content)
    repo.comments.add(comment)
    await repo.commit()
    await repo.refresh(comment)
    return comment


@comments_router.delete(
    "/{post_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a comment",
)
async def delete_comment(
    post_id: uuid.UUID,
    comment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    repo: BaseRepo = Depends(get_repo),
) -> None:
    comment = await repo.comments.get(comment_id)
    if comment is None or comment.post_id != post_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found"
        )
    if comment.author_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not your comment"
        )
    await repo.comments.delete(comment)
    await repo.commit()
