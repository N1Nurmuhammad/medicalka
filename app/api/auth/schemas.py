"""Schemas for the authentication endpoints."""

from pydantic import BaseModel, EmailStr, Field

from ..common import FULL_NAME_PATTERN, USERNAME_PATTERN


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(pattern=USERNAME_PATTERN)
    full_name: str = Field(pattern=FULL_NAME_PATTERN)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenPair(BaseModel):
    """Issued access + refresh tokens (returned by /login and /refresh)."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    # Optional: also revoke this refresh token alongside the access token.
    refresh_token: str | None = None


class VerifyEmailResponse(BaseModel):
    verified: bool
    detail: str
