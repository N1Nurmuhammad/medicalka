"""Data access for the aggregated feed (users with their posts + likes)."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from ..models import Post, User
from .base import _SessionRepo


class FeedRepo(_SessionRepo):
    async def users_with_posts(
        self, *, limit: int, offset: int
    ) -> tuple[Sequence[User], int]:
        """Paginated users, each with their posts (+ likes) eager-loaded."""
        total = await self.session.scalar(select(func.count()).select_from(User))
        rows = await self.session.execute(
            select(User)
            .options(selectinload(User.posts).selectinload(Post.likes))
            .order_by(User.created_at.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(rows.scalars().all()), int(total or 0)
