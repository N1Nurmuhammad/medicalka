"""Authentication business logic: registration, login, email verification.

Lives in the auth module (next to its router/views). Raises FastAPI
HTTPExceptions with the correct status codes (TZ 1.4 / 1.7). Cross-cutting
helpers it builds on — password hashing/JWT — live in app/services/security.py.
"""

import datetime as dt
import secrets
import uuid

import jwt
from fastapi import HTTPException, status

from ...config import EMAIL_VERIFICATION_TTL_HOURS, TZINFO
from ...database.models import EmailVerificationToken, User
from ...database.repo import BaseRepo
from ...services.clock import now
from ...services.security import (
    REFRESH_TOKEN,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    token_remaining_seconds,
    verify_password,
)
from ...services.token_store import TokenDenylist
from .schemas import LoginRequest, RegisterRequest


async def register_user(repo: BaseRepo, data: RegisterRequest) -> tuple[User, str]:
    """Create an unverified user + a verification token. Returns (user, token).

    The token is returned (and surfaced by the endpoint) since there is no real
    SMTP in this task — see TZ 1.2.
    """
    if await repo.users.get_by_email(data.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already registered"
        )
    if await repo.users.get_by_username(data.username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Username already taken"
        )

    user = User(
        email=data.email,
        username=data.username,
        full_name=data.full_name,
        password_hash=await hash_password(data.password),
        is_verified=False,
    )
    await repo.users.create(user)  # add + flush -> user.id is now available

    token = _issue_verification_token(repo, user)
    await repo.commit()
    await repo.refresh(user)
    return user, token


def _issue_verification_token(repo: BaseRepo, user: User) -> str:
    raw = secrets.token_urlsafe(32)
    expires = now() + dt.timedelta(hours=EMAIL_VERIFICATION_TTL_HOURS)
    repo.verification_tokens.add(
        EmailVerificationToken(user_id=user.id, token=raw, expires_at=expires)
    )
    return raw


def _token_pair(subject, version: int) -> dict:
    return {
        "access_token": create_access_token(subject, version),
        "refresh_token": create_refresh_token(subject, version),
        "token_type": "bearer",
    }


async def authenticate(
    repo: BaseRepo, denylist: TokenDenylist, data: LoginRequest
) -> dict:
    """Verify credentials and return an access + refresh token pair.

    The current token version (for logout-everywhere) is read from Redis, not the
    DB, and stamped into the tokens.
    """
    user = await repo.users.get_by_email(data.email)
    if user is None or not await verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    version = await denylist.user_token_version(user.id)
    return _token_pair(user.id, version)


async def refresh_tokens(
    repo: BaseRepo, denylist: TokenDenylist, refresh_token: str
) -> dict:
    """Rotate a refresh token: validate it, revoke it, and issue a fresh pair.

    Rotation + denylist gives reuse detection: a refresh token is single-use, so
    replaying an already-rotated (revoked) one is rejected.
    """
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )
    try:
        payload = decode_token(refresh_token)
    except jwt.PyJWTError:
        raise invalid from None
    if payload.get("type") != REFRESH_TOKEN or "jti" not in payload:
        raise invalid
    if await denylist.is_revoked(payload["jti"]):
        raise invalid

    try:
        user = await repo.users.get(uuid.UUID(payload["sub"]))
    except (KeyError, ValueError):
        raise invalid from None
    if user is None:
        raise invalid
    # reject tokens minted before a "log out everywhere" (Redis version bump)
    version = await denylist.user_token_version(user.id)
    if payload.get("ver", 0) != version:
        raise invalid

    # single-use: revoke the presented refresh token before issuing a new pair
    await denylist.revoke(payload["jti"], token_remaining_seconds(payload))
    return _token_pair(user.id, version)


async def verify_email(repo: BaseRepo, token: str) -> None:
    """Mark the user verified if the token is valid and unexpired."""
    record = await repo.verification_tokens.get_by_token(token)
    current = now()

    expired = record is not None and _aware(record.expires_at) < current
    if record is None or record.used_at is not None or expired:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )

    user = await repo.users.get(record.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="User no longer exists"
        )

    user.is_verified = True
    record.used_at = current
    await repo.commit()


def _aware(value: dt.datetime) -> dt.datetime:
    """Attach the app timezone to naive timestamps (SQLite) for safe comparison.

    Naive values come back from SQLite carrying the wall-clock of the zone that
    produced them (the app timezone), so tag them with TZINFO. On Postgres the
    value is already timezone-aware and returned unchanged.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=TZINFO)
    return value
