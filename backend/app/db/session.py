"""Lazy PostgreSQL engine and session factory configuration.

Connection is created only when DATABASE_URL is configured and a session is requested.
Configures pool_pre_ping, pool_recycle, pool_timeout, and explicit rollback on error.
"""

from collections.abc import Generator
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings, normalize_database_url


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy engine for PostgreSQL."""
    settings = get_settings()
    db_url = normalize_database_url(settings.database_url)
    if not settings.database_configured or not db_url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set it in backend/.env before opening a DB session."
        )

    engine_kwargs: dict[str, Any] = {
        "echo": settings.db_echo,
        "future": True,
    }
    is_sqlite = db_url.lower().startswith("sqlite")
    if settings.db_pool_mode == "null":
        engine_kwargs["poolclass"] = NullPool
    else:
        engine_kwargs["pool_pre_ping"] = True
        if not is_sqlite:
            engine_kwargs["pool_size"] = settings.db_pool_size
            engine_kwargs["max_overflow"] = settings.db_max_overflow
            engine_kwargs["pool_timeout"] = settings.db_pool_timeout_seconds
            engine_kwargs["pool_recycle"] = settings.db_pool_recycle_seconds

    if settings.db_disable_prepared_statements and not is_sqlite:
        engine_kwargs["connect_args"] = {"prepare_threshold": None}

    return create_engine(db_url, **engine_kwargs)


def get_session_factory() -> sessionmaker[Session]:
    """Return a SQLAlchemy sessionmaker bound to the configured engine."""
    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session per request."""
    session = get_session_factory()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
