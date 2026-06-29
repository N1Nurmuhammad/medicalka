"""Repository foundation: the session-carrying base, the DI root and the
FastAPI dependency.

Per-entity repositories live in sibling modules (e.g. `user.py`) and are exposed
as cached properties on `BaseRepo`:

    repo.users.get_by_email(...)
    repo.posts.list(...)

Add a new model by writing a `<Model>Repo` in its own module and adding a
cached_property here.
"""

from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from ..config import SessionLocal

if TYPE_CHECKING:
    from .comment import CommentRepo
    from .feed import FeedRepo
    from .like import LikeRepo
    from .post import PostRepo
    from .user import UserRepo
    from .verification import VerificationTokenRepo


@dataclass
class _SessionRepo:
    """Base for every sub-repository: just carries the session."""

    session: AsyncSession


@dataclass
class BaseRepo:
    """DI root. Holds the session; sub-repos hang off it as properties."""

    session: AsyncSession

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()

    async def refresh(self, instance) -> None:
        await self.session.refresh(instance)

    # Local imports below keep base.py free of base<->entity import cycles.

    @cached_property
    def users(self) -> "UserRepo":
        from .user import UserRepo

        return UserRepo(self.session)

    @cached_property
    def verification_tokens(self) -> "VerificationTokenRepo":
        from .verification import VerificationTokenRepo

        return VerificationTokenRepo(self.session)

    @cached_property
    def posts(self) -> "PostRepo":
        from .post import PostRepo

        return PostRepo(self.session)

    @cached_property
    def comments(self) -> "CommentRepo":
        from .comment import CommentRepo

        return CommentRepo(self.session)

    @cached_property
    def likes(self) -> "LikeRepo":
        from .like import LikeRepo

        return LikeRepo(self.session)

    @cached_property
    def feed(self) -> "FeedRepo":
        from .feed import FeedRepo

        return FeedRepo(self.session)


async def get_repo():
    """FastAPI dependency yielding a BaseRepo bound to a fresh session."""
    async with SessionLocal() as session:
        yield BaseRepo(session)
