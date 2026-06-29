"""Shared API-layer helpers reused across feature views.

Response shaping and ownership guards live here so individual `views.py` modules
stay focused on routing + orchestration.
"""

from fastapi import HTTPException, status

from ..database.models import Post, User
from .posts.schemas import PostOut


def post_to_out(post: Post, likes_count: int) -> PostOut:
    """Serialize a Post into its public shape with an explicit like count.

    The count is passed in (from a SQL COUNT or a loaded collection) so this
    helper never triggers a lazy load of the likes relationship.
    """
    return PostOut(
        id=post.id,
        author_id=post.author_id,
        title=post.title,
        content=post.content,
        created_at=post.created_at,
        updated_at=post.updated_at,
        likes_count=likes_count,
    )


def ensure_post_owner(post: Post | None, user: User, label: str = "post") -> Post:
    """404 if the post is missing, 403 if `user` is not its author."""
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"{label.title()} not found"
        )
    if post.author_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=f"Not your {label}"
        )
    return post
