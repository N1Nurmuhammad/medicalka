"""Admin module: technical cleanup handle."""

from . import views  # noqa: F401 — importing registers the endpoints onto `router`
from .router import router

__all__ = ["router"]
