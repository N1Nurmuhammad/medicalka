"""Data access for the `comments` table."""

import uuid

from ..models import Comment
from .base import _SessionRepo


class CommentRepo(_SessionRepo):
    def add(self, comment: Comment) -> Comment:
        self.session.add(comment)
        return comment

    async def get(self, comment_id: uuid.UUID) -> Comment | None:
        return await self.session.get(Comment, comment_id)

    async def delete(self, comment: Comment) -> None:
        await self.session.delete(comment)
