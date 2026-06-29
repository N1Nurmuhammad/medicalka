"""Authentication endpoints, registered on the auth router.

Handlers attach to the router defined in router.py via the `@auth_router.*`
decorators; importing this module is what wires the routes.
"""

from fastapi import Depends, HTTPException, Request, status

from ... import config
from ...database.models import User
from ...database.repo import BaseRepo, get_repo
from ...services.ratelimit import RateLimiter, client_key, get_rate_limiter
from ...services.security import decode_token, token_remaining_seconds
from ...services.token_store import TokenDenylist, get_token_denylist
from ..users.schemas import UserOut
from . import service as auth_service
from .deps import access_payload, get_current_user
from .router import router as auth_router
from .schemas import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    VerifyEmailResponse,
)


@auth_router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(data: RegisterRequest, repo: BaseRepo = Depends(get_repo)) -> dict:
    """Create an unverified user. When EMAIL_ENABLED, a verification email is
    sent via Celery + SMTP; otherwise the token is returned in the response so
    the flow is usable without a mail server (TZ 1.2)."""
    user, token = await auth_service.register_user(repo, data)

    response: dict = {"user": UserOut.model_validate(user).model_dump(mode="json")}
    if config.EMAIL_ENABLED:
        # enqueue lazily so the API only touches the broker when email is on
        from ...workers.tasks import send_verification_email_task

        send_verification_email_task.delay(user.email, token)
        response["email_sent"] = True
    else:
        response["verification_token"] = token
    return response


@auth_router.post("/login", response_model=TokenPair, summary="Log in")
async def login(
    data: LoginRequest,
    request: Request,
    repo: BaseRepo = Depends(get_repo),
    limiter: RateLimiter = Depends(get_rate_limiter),
    denylist: TokenDenylist = Depends(get_token_denylist),
) -> TokenPair:
    # Bonus: bruteforce protection — lock the (IP, email) key after N failures.
    key = client_key(request, data.email)
    await limiter.check(key)
    try:
        tokens = await auth_service.authenticate(repo, denylist, data)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            await limiter.record_failure(key)
        raise
    await limiter.record_success(key)
    return TokenPair(**tokens)


@auth_router.post("/refresh", response_model=TokenPair, summary="Rotate tokens")
async def refresh(
    data: RefreshRequest,
    repo: BaseRepo = Depends(get_repo),
    denylist: TokenDenylist = Depends(get_token_denylist),
) -> TokenPair:
    tokens = await auth_service.refresh_tokens(repo, denylist, data.refresh_token)
    return TokenPair(**tokens)


@auth_router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Log out (revoke the current token)",
)
async def logout(
    data: LogoutRequest | None = None,
    payload: dict = Depends(access_payload),
    denylist: TokenDenylist = Depends(get_token_denylist),
) -> None:
    # revoke the presented access token until it would expire anyway
    await denylist.revoke(payload["jti"], token_remaining_seconds(payload))
    # optionally revoke the paired refresh token too
    if data and data.refresh_token:
        try:
            refresh_payload = decode_token(data.refresh_token)
        except Exception:  # noqa: BLE001 - a bad refresh token just isn't revoked
            return
        if "jti" in refresh_payload:
            await denylist.revoke(
                refresh_payload["jti"], token_remaining_seconds(refresh_payload)
            )


@auth_router.post(
    "/logout-all",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Log out everywhere (revoke all of the user's tokens)",
)
async def logout_all(
    payload: dict = Depends(access_payload),
    denylist: TokenDenylist = Depends(get_token_denylist),
) -> None:
    # bump the user's token version in Redis — every previously-issued access AND
    # refresh token (which embed the old version) instantly fails validation. The
    # user id comes from the validated token, so this touches no database.
    await denylist.bump_user_token_version(payload["sub"])


@auth_router.get("/me", response_model=UserOut, summary="Get the current user")
async def me(user: User = Depends(get_current_user)) -> User:
    return user


@auth_router.get(
    "/verify-email",
    response_model=VerifyEmailResponse,
    summary="Verify an email by token",
)
async def verify_email(
    token: str, repo: BaseRepo = Depends(get_repo)
) -> VerifyEmailResponse:
    await auth_service.verify_email(repo, token)
    return VerifyEmailResponse(verified=True, detail="Email verified")
