"""Schemas for the /feed (a.k.a. /all) aggregated listing (TZ 1.5)."""

import uuid

from pydantic import BaseModel


class FeedPostOut(BaseModel):
    id: uuid.UUID
    title: str
    content: str
    likes: list[uuid.UUID]


class FeedUserOut(BaseModel):
    username: str
    posts: list[FeedPostOut]
