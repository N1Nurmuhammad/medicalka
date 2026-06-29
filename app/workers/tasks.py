"""Periodic Celery tasks.

The app's data layer is async (asyncpg) while Celery tasks are sync, so each
DB task drives the async repository via `asyncio.run`. Because `asyncio.run`
opens a fresh event loop per call, each task uses its OWN engine with a NullPool
— no pooled connection survives between runs (reusing the app's shared engine
would hand a new loop a connection bound to a previous, now-closed loop). The
business logic itself stays in app/services/ (cleanup + notifications).
"""

import asyncio
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from ..config import DATABASE_URL
from ..database.repo import BaseRepo
from ..services.cleanup import delete_old_posts, delete_stale_unverified_users
from ..services.notifications import get_token_sender
from .celery_app import celery


async def _with_repo(fn: Callable[[BaseRepo], Awaitable[int]]) -> int:
    """Run `fn(repo)` against a fresh per-run engine/session, then dispose it."""
    engine = create_async_engine(DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            return await fn(BaseRepo(session))
    finally:
        await engine.dispose()


@celery.task(name="app.workers.tasks.cleanup_unverified_users_task")
def cleanup_unverified_users_task() -> int:
    """Delete stale unverified users. Returns the number deleted."""
    deleted = asyncio.run(_with_repo(delete_stale_unverified_users))
    print(f"[CLEANUP] removed {deleted} unverified user(s)", flush=True)
    return deleted


@celery.task(name="app.workers.tasks.cleanup_old_posts_task")
def cleanup_old_posts_task() -> int:
    """Delete posts older than POST_TTL_DAYS. Returns the number deleted."""
    deleted = asyncio.run(_with_repo(delete_old_posts))
    print(f"[CLEANUP] removed {deleted} old post(s)", flush=True)
    return deleted


@celery.task(name="app.workers.tasks.send_verification_email_task")
def send_verification_email_task(to_email: str, token: str) -> bool:
    """Deliver the verification token via the configured TokenSender."""
    return get_token_sender().send(to_email, token)
