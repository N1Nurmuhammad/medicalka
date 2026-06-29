"""Data access for the `likes` table."""

import uuid

from sqlalchemy import select

from ..models import Like
from .base import _SessionRepo


class LikeRepo(_SessionRepo):
    async def get(self, user_id: uuid.UUID, post_id: uuid.UUID) -> Like | None:
        rows = await self.session.execute(
            select(Like).where(Like.user_id == user_id, Like.post_id == post_id)
        )
        return rows.scalar_one_or_none()

    def add(self, like: Like) -> Like:
        self.session.add(like)
        return like

    async def delete(self, like: Like) -> None:
        await self.session.delete(like)
