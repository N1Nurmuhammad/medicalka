"""Posts module: post CRUD with pagination/search/filtering."""

from . import views  # noqa: F401 — importing registers the endpoints onto `router`
from .router import router

__all__ = ["router"]
