"""Shared API-layer schema pieces: validation constants + pagination envelope.

Used across feature modules (auth/users share the field patterns; posts/feed
share the Page envelope), so they live here rather than in any one feature.
"""

from typing import Generic, TypeVar

from pydantic import BaseModel

# Reusable field constraints (see TZ 1.7).
USERNAME_PATTERN = r"^[A-Za-z0-9_]{3,32}$"
FULL_NAME_PATTERN = r"^[A-Za-zА-Яа-яЁё\- ]{2,100}$"

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Generic pagination envelope used by list endpoints."""

    items: list[T]
    total: int
    page: int
    page_size: int
