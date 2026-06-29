"""API package: aggregates per-feature routers under the versioned prefix.

Each feature is a vertical-slice package (router + views + schemas, plus
service/deps for auth). Everything is mounted under API_V1_STR (/api/v1), so a
future /api/v2 can coexist by adding a second aggregate router here.
"""

from fastapi import APIRouter

from ..config import API_V1_STR
from . import admin, auth, comments, feed, health, likes, posts, users

api_router = APIRouter(prefix=API_V1_STR)
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(posts.router)
api_router.include_router(comments.router)
api_router.include_router(likes.router)
api_router.include_router(feed.router)
api_router.include_router(admin.router)

__all__ = ["api_router"]
