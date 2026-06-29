"""Auth module: authentication endpoints and shared auth dependencies."""

from . import views  # noqa: F401 — importing registers the endpoints onto `router`
from .deps import get_current_user, require_admin, require_verified
from .router import router

__all__ = [
    "get_current_user",
    "require_admin",
    "require_verified",
    "router",
]
