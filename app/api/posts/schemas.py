"""Schemas for post resources."""

import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict, Field

from ..comments.schemas import CommentOut


class PostCreate(BaseModel):
    title: str = Field(min_length=5, max_length=255)
    content: str = Field(min_length=1, max_length=10_000)


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=255)
    content: str | None = Field(default=None, min_length=1, max_length=10_000)


class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    author_id: uuid.UUID
    title: str
    content: str
    created_at: dt.datetime
    updated_at: dt.datetime
    likes_count: int = 0


class PostDetailOut(PostOut):
    """Detailed post view including its comments (TZ 1.3)."""

    comments: list[CommentOut] = []
