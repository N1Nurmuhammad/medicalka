"""Centralized configuration, all from environment variables.

Mirrors the layout of the reference project: a flat module of constants read
from the environment at import time. Secrets (JWT key, DB credentials, admin
token) never have meaningful defaults committed here — see .claude/rules.
"""

import os
from zoneinfo import ZoneInfo

# --- timezone ---
# Application timezone. Timestamps are stored as absolute instants (UTC under the
# hood on Postgres); this zone is what app-generated datetimes carry and what
# Celery Beat schedules against. Override via the TZ env var.
TIMEZONE: str = os.environ.get("TZ", "Asia/Tashkent")
TZINFO = ZoneInfo(TIMEZONE)

# --- database ---
# Async SQLAlchemy URL. In Docker this points at the "db" service.
DATABASE_URL: str = os.environ.get(
    "DATABASE_URL",
    "postgresql+asyncpg://social:social@db:5432/social",
)

# --- api ---
# All endpoints are served under this versioned prefix (e.g. /api/v1/auth/login).
API_V1_STR: str = "/api/v1"

# --- database connection pool ---
# Sized for concurrency: handlers can hold a connection across a slow bcrypt
# hash, so the pool must cover peak concurrent requests. pool_size + max_overflow
# must stay under Postgres' max_connections (default 100) across all app workers.
DB_POOL_SIZE: int = int(os.environ.get("DB_POOL_SIZE", "20"))
DB_MAX_OVERFLOW: int = int(os.environ.get("DB_MAX_OVERFLOW", "30"))
DB_POOL_TIMEOUT: int = int(os.environ.get("DB_POOL_TIMEOUT", "30"))

# --- auth / JWT ---
JWT_SECRET: str = os.environ.get("JWT_SECRET", "change-me-in-env")
JWT_ALGORITHM: str = os.environ.get("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
    os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
)
# Refresh tokens are long-lived; /auth/refresh rotates them and revoked tokens
# are tracked in the Redis denylist (see app/services/token_store.py).
REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.environ.get("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

# --- email verification ---
# How long an email-verification token stays valid.
EMAIL_VERIFICATION_TTL_HOURS: int = int(
    os.environ.get("EMAIL_VERIFICATION_TTL_HOURS", "24")
)
# Unverified users older than this are eligible for cleanup.
UNVERIFIED_USER_TTL_HOURS: int = int(os.environ.get("UNVERIFIED_USER_TTL_HOURS", "48"))

# --- admin / ops ---
# Shared secret for the technical cleanup handle (X-Admin-Token header).
ADMIN_TOKEN: str = os.environ.get("ADMIN_TOKEN", "change-me-admin")


def _as_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


# --- email (bonus: real SMTP) ---
# When disabled (default), registration just returns the token in the response.
# When enabled, a verification email is sent via Celery + SMTP.
EMAIL_ENABLED: bool = _as_bool(os.environ.get("EMAIL_ENABLED", "false"))
SMTP_HOST: str = os.environ.get("SMTP_HOST", "")
SMTP_PORT: int = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER: str = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD: str = os.environ.get("SMTP_PASSWORD", "")
SMTP_USE_TLS: bool = _as_bool(os.environ.get("SMTP_USE_TLS", "true"))
EMAIL_FROM: str = os.environ.get("EMAIL_FROM", "no-reply@example.com")
# Public base URL used to build verification links in emails.
APP_BASE_URL: str = os.environ.get("APP_BASE_URL", "http://localhost:8000")

# --- post TTL (bonus: auto-delete old posts) ---
# 0 disables the periodic post cleanup.
POST_TTL_DAYS: int = int(os.environ.get("POST_TTL_DAYS", "0"))
POST_CLEANUP_INTERVAL_SECONDS: int = int(
    os.environ.get("POST_CLEANUP_INTERVAL_SECONDS", "86400")
)

# --- login rate limiting (bonus: bruteforce protection, Redis-backed) ---
# Redis stores the per-(IP, email) failure counters / lockouts so the limit
# holds across every API worker. RabbitMQ remains the Celery broker; Redis is
# used only as this shared rate-limit store.
REDIS_URL: str = os.environ.get("REDIS_URL", "redis://redis:6379/0")
LOGIN_MAX_ATTEMPTS: int = int(os.environ.get("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_SECONDS: int = int(os.environ.get("LOGIN_WINDOW_SECONDS", "300"))
LOGIN_LOCKOUT_SECONDS: int = int(os.environ.get("LOGIN_LOCKOUT_SECONDS", "300"))

# --- celery / broker (RabbitMQ) ---
CELERY_BROKER_URL: str = os.environ.get(
    "CELERY_BROKER_URL", "amqp://guest:guest@rabbitmq:5672//"
)
# rpc:// keeps task results on the broker, so no separate result store needed.
CELERY_RESULT_BACKEND: str = os.environ.get("CELERY_RESULT_BACKEND", "rpc://")
# How often celery-beat runs the unverified-user cleanup (seconds).
CLEANUP_INTERVAL_SECONDS: int = int(os.environ.get("CLEANUP_INTERVAL_SECONDS", "3600"))

# --- pagination ---
DEFAULT_PAGE_SIZE: int = 20
MAX_PAGE_SIZE: int = 100
