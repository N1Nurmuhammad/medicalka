"""Cleanup of stale unverified users (TZ 1.2 / 1.11).

Pure business logic kept free of Celery so it can be called directly from a
worker task, an admin endpoint, or a test.
"""

import datetime as dt

from ..config import POST_TTL_DAYS, UNVERIFIED_USER_TTL_HOURS
from ..database.repo import BaseRepo
from .clock import now


async def delete_stale_unverified_users(
    repo: BaseRepo, ttl_hours: int = UNVERIFIED_USER_TTL_HOURS
) -> int:
    """Delete unverified users older than ttl_hours. Returns deleted count."""
    cutoff = now() - dt.timedelta(hours=ttl_hours)
    deleted = await repo.users.delete_unverified_older_than(cutoff)
    await repo.commit()
    return deleted


async def delete_old_posts(repo: BaseRepo, ttl_days: int = POST_TTL_DAYS) -> int:
    """Delete posts older than ttl_days (bonus). ttl_days<=0 is a no-op."""
    if ttl_days <= 0:
        return 0
    cutoff = now() - dt.timedelta(days=ttl_days)
    deleted = await repo.posts.delete_older_than(cutoff)
    await repo.commit()
    return deleted
