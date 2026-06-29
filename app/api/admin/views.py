"""Admin/ops endpoint: technical handle to trigger unverified-user cleanup.

Guarded by a shared-secret header (X-Admin-Token), not full auth — per TZ 1.2
this is fine as a technical handle. The same cleanup also runs automatically
via Celery beat (see app/workers).
"""

from fastapi import Depends, Query

from ...database.repo import BaseRepo, get_repo
from ...services.cleanup import delete_stale_unverified_users
from .router import router as admin_router


@admin_router.post("/cleanup-unverified", summary="Delete stale unverified users")
async def cleanup_unverified(
    repo: BaseRepo = Depends(get_repo),
    background: bool = Query(
        False, description="If true, enqueue the Celery task instead of running inline"
    ),
) -> dict:
    if background:
        # import lazily so the API doesn't hard-depend on a running broker
        from ...workers.tasks import cleanup_unverified_users_task

        task = cleanup_unverified_users_task.delay()
        return {"enqueued": True, "task_id": task.id}

    deleted = await delete_stale_unverified_users(repo)
    return {"enqueued": False, "deleted": deleted}
