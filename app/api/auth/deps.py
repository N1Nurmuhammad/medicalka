"""Auth dependencies: resolve the current user from a Bearer token and gate
endpoints on verification status / the admin handle.

Lives in the auth module; other modules import these guards from here via
`from ..auth.deps import get_current_user, require_verified`.
"""

import uuid

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ...config import ADMIN_TOKEN
from ...database.models import User
from ...database.repo import BaseRepo, get_repo
from ...services.security import ACCESS_TOKEN, decode_token
from ...services.token_store import TokenDenylist, get_token_denylist

_bearer = HTTPBearer(auto_error=False)

_credentials_error = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or missing authentication credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


async def access_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    denylist: TokenDenylist = Depends(get_token_denylist),
) -> dict:
    """Validate the bearer access token: signature, `type`, and not revoked.

    Returns the decoded claims. Shared by `get_current_user` and `/auth/logout`
    (FastAPI caches it within a request, so the token is validated once).
    """
    if credentials is None:
        raise _credentials_error
    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError:
        raise _credentials_error from None
    if (
        payload.get("type") != ACCESS_TOKEN
        or "jti" not in payload
        or "sub" not in payload
    ):
        raise _credentials_error
    if await denylist.is_revoked(payload["jti"]):
        raise _credentials_error
    # "log out everywhere": reject tokens minted before the user's version bump.
    # This is a Redis lookup — token validation never touches the database.
    if payload.get("ver", 0) != await denylist.user_token_version(payload["sub"]):
        raise _credentials_error
    return payload


async def get_current_user(
    payload: dict = Depends(access_payload),
    repo: BaseRepo = Depends(get_repo),
) -> User:
    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError):
        raise _credentials_error from None
    user = await repo.users.get(user_id)
    if user is None:
        raise _credentials_error
    return user


async def require_verified(user: User = Depends(get_current_user)) -> User:
    """Allow only verified users (creating posts/comments)."""
    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified",
        )
    return user


async def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    """Gate the technical cleanup handle on a shared secret header."""
    if not x_admin_token or x_admin_token != ADMIN_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin token required"
        )
