"""Data access for the `posts` table (incl. pagination/search/date filters)."""

import datetime as dt
import uuid
from collections.abc import Sequence

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from ..models import Like, Post
from .base import _SessionRepo


class PostRepo(_SessionRepo):
    def add(self, post: Post) -> Post:
        self.session.add(post)
        return post

    async def get(self, post_id: uuid.UUID) -> Post | None:
        return await self.session.get(Post, post_id)

    async def get_with_comments(self, post_id: uuid.UUID) -> Post | None:
        # Only the relationships actually serialized are eager-loaded: comments
        # (the detail view lists them) and likes (counted via len on one post).
        # `author` is NOT loaded — responses expose author_id (the FK column),
        # not the author object.
        rows = await self.session.execute(
            select(Post)
            .where(Post.id == post_id)
            .options(
                selectinload(Post.comments),
                selectinload(Post.likes),
            )
        )
        return rows.scalar_one_or_none()

    async def delete(self, post: Post) -> None:
        await self.session.delete(post)

    async def delete_older_than(self, cutoff: dt.datetime) -> int:
        """Delete posts created at/before `cutoff`. Returns deleted count."""
        result = await self.session.execute(
            sa_delete(Post).where(Post.created_at <= cutoff)
        )
        return result.rowcount or 0

    def _filtered_query(
        self,
        search: str | None,
        date_from: dt.datetime | None,
        date_to: dt.datetime | None,
    ):
        query = select(Post)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                or_(Post.title.ilike(pattern), Post.content.ilike(pattern))
            )
        if date_from is not None:
            query = query.where(Post.created_at >= date_from)
        if date_to is not None:
            query = query.where(Post.created_at <= date_to)
        return query

    async def list(
        self,
        *,
        limit: int,
        offset: int,
        search: str | None = None,
        date_from: dt.datetime | None = None,
        date_to: dt.datetime | None = None,
    ) -> tuple[Sequence[tuple[Post, int]], int]:
        """Paginated, searchable, date-filtered posts (newest first).

        Returns (post, likes_count) pairs + the overall total. The like count is
        a SQL COUNT scalar subquery, so no Like rows are loaded into memory just
        to size them — and `author` is not fetched (only author_id is exposed).
        """
        base = self._filtered_query(search, date_from, date_to)
        total = await self.session.scalar(
            select(func.count()).select_from(base.subquery())
        )
        likes_count = (
            select(func.count(Like.id))
            .where(Like.post_id == Post.id)
            .correlate(Post)
            .scalar_subquery()
        )
        rows = await self.session.execute(
            base.add_columns(likes_count.label("likes_count"))
            .order_by(Post.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return [(row[0], int(row[1])) for row in rows.all()], int(total or 0)
