"""Security primitives: password hashing (bcrypt) and JWT encode/decode.

A cross-cutting helper (used by the auth module and its deps). No DB or
framework imports here so it stays trivially unit-testable.

bcrypt is CPU-bound and deliberately slow (~tens of ms at the default cost),
which would block the async event loop if called inline. So `hash_password` /
`verify_password` are async and offload the work to a worker thread via
`anyio.to_thread.run_sync`. bcrypt's C extension releases the GIL while hashing,
so this yields real parallelism, not just GIL contention. JWT signing/verifying
is cheap (HMAC), so it stays synchronous.
"""

import datetime as dt
import uuid

import anyio
import bcrypt
import jwt

from ..config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_SECRET,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from .clock import now as _now

# token "type" claim values
ACCESS_TOKEN = "access"
REFRESH_TOKEN = "refresh"

# bcrypt hard-limits the input to 72 bytes; truncate so long passwords don't
# raise (length is also bounded by schema validation).
_BCRYPT_MAX_BYTES = 72


def _hash_password_sync(password: str) -> str:
    pw = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    return bcrypt.hashpw(pw, bcrypt.gensalt()).decode("utf-8")


def _verify_password_sync(password: str, password_hash: str) -> bool:
    pw = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    try:
        return bcrypt.checkpw(pw, password_hash.encode("utf-8"))
    except ValueError:
        return False


async def hash_password(password: str) -> str:
    """Hash a password (bcrypt) off the event loop, in a worker thread."""
    return await anyio.to_thread.run_sync(_hash_password_sync, password)


async def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password (bcrypt) off the event loop, in a worker thread."""
    return await anyio.to_thread.run_sync(
        _verify_password_sync, password, password_hash
    )


def _create_token(
    subject: uuid.UUID | str,
    token_type: str,
    expires_delta: dt.timedelta,
    version: int,
) -> str:
    issued_at = _now()
    payload = {
        "sub": str(subject),
        "jti": uuid.uuid4().hex,  # unique id so this token can be revoked
        "ver": version,  # user's token_version — bumped to revoke all tokens
        "iat": issued_at,
        "exp": issued_at + expires_delta,
        "type": token_type,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def create_access_token(subject: uuid.UUID | str, version: int = 0) -> str:
    return _create_token(
        subject,
        ACCESS_TOKEN,
        dt.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        version,
    )


def create_refresh_token(subject: uuid.UUID | str, version: int = 0) -> str:
    return _create_token(
        subject, REFRESH_TOKEN, dt.timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS), version
    )


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises jwt.PyJWTError on any problem."""
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])


def token_remaining_seconds(payload: dict) -> int:
    """Seconds until `payload`'s `exp` (>=0) — the denylist TTL for revocation."""
    return max(0, int(payload["exp"] - _now().timestamp()))
