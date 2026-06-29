"""The comments APIRouter instance (nested under /posts)."""

from fastapi import APIRouter

router = APIRouter(prefix="/posts", tags=["comments"])
