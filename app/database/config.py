"""Database engine and session factory.

Schema creation/migration is owned by Alembic (see alembic/ and entrypoint.sh),
not by this module — so there is no create_all here.
"""

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from ..config import (
    DATABASE_URL,
    DB_MAX_OVERFLOW,
    DB_POOL_SIZE,
    DB_POOL_TIMEOUT,
)

_engine_kwargs: dict = {"echo": False, "pool_pre_ping": True}
# QueuePool sizing only applies to a real server (Postgres); SQLite (tests) uses
# its own pool and rejects these args.
if DATABASE_URL.startswith("postgresql"):
    _engine_kwargs.update(
        pool_size=DB_POOL_SIZE,
        max_overflow=DB_MAX_OVERFLOW,
        pool_timeout=DB_POOL_TIMEOUT,
        pool_recycle=1800,
    )

engine = create_async_engine(DATABASE_URL, **_engine_kwargs)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
