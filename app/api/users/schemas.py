"""Schemas for user representation and updates."""

import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict, Field

from ..common import FULL_NAME_PATTERN, USERNAME_PATTERN


class UserOut(BaseModel):
    """Public representation of a user (never exposes the password hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    username: str
    full_name: str
    is_verified: bool
    created_at: dt.datetime


class UserUpdate(BaseModel):
    """Profile edit for the current user (full_name / username)."""

    full_name: str | None = Field(default=None, pattern=FULL_NAME_PATTERN)
    username: str | None = Field(default=None, pattern=USERNAME_PATTERN)
