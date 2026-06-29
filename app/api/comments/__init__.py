"""Comments module: comment list/add/delete."""

from . import views  # noqa: F401 — importing registers the endpoints onto `router`
from .router import router

__all__ = ["router"]
