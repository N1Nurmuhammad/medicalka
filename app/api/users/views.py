"""User management endpoints, registered on the users router."""

from fastapi import Depends, HTTPException, status

from ...database.models import User
from ...database.repo import BaseRepo, get_repo
from ..auth.deps import get_current_user
from .router import router as users_router
from .schemas import UserOut, UserUpdate


@users_router.patch(
    "/me", response_model=UserOut, summary="Update the current user's profile"
)
async def update_me(
    data: UserUpdate,
    user: User = Depends(get_current_user),
    repo: BaseRepo = Depends(get_repo),
) -> User:
    if data.username and data.username != user.username:
        if await repo.users.get_by_username(data.username):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already taken",
            )
        user.username = data.username
    if data.full_name:
        user.full_name = data.full_name

    # get_current_user shares this request's repo/session (FastAPI caches the
    # dependency), so `user` is already attached here — just commit.
    await repo.commit()
    await repo.refresh(user)
    return user
