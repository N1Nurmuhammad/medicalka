"""Repository package: the DI root (BaseRepo) plus one module per entity."""

from .base import BaseRepo, get_repo
from .comment import CommentRepo
from .feed import FeedRepo
from .like import LikeRepo
from .post import PostRepo
from .user import UserRepo
from .verification import VerificationTokenRepo

__all__ = [
    "BaseRepo",
    "CommentRepo",
    "FeedRepo",
    "LikeRepo",
    "PostRepo",
    "UserRepo",
    "VerificationTokenRepo",
    "get_repo",
]
