"""Data access for the `users` table."""

import datetime as dt
import uuid

from sqlalchemy import delete, select

from ..models import User
from .base import _SessionRepo


class UserRepo(_SessionRepo):
    async def get(self, user_id: uuid.UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        rows = await self.session.execute(select(User).where(User.email == email))
        return rows.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        rows = await self.session.execute(select(User).where(User.username == username))
        return rows.scalar_one_or_none()

    def add(self, user: User) -> User:
        self.session.add(user)
        return user

    async def create(self, user: User) -> User:
        """Persist a new user and flush so its generated id is available."""
        self.session.add(user)
        await self.session.flush()
        return user

    async def delete_unverified_older_than(self, cutoff: dt.datetime) -> int:
        """Delete unverified users created at/before `cutoff`. Returns count."""
        result = await self.session.execute(
            delete(User).where(User.is_verified.is_(False), User.created_at <= cutoff)
        )
        return result.rowcount or 0
