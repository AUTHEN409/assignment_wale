"""Unit tests for Supabase PostgreSQL / Supavisor connection compatibility."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from sqlalchemy.pool import NullPool

from app.core.config import Settings, normalize_database_url
from app.db.session import get_engine


def test_normalize_database_url_schemes_and_query_params() -> None:
    assert (
        normalize_database_url(
            "postgresql://user:pass@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
            "?sslmode=require&connect_timeout=10"
        )
        == "postgresql+psycopg://user:pass@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
        "?sslmode=require&connect_timeout=10"
    )
    assert (
        normalize_database_url("postgres://u:p@host:5432/db?sslmode=require")
        == "postgresql+psycopg://u:p@host:5432/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )
    assert normalize_database_url("sqlite:///./local.db") == "sqlite:///./local.db"
    assert normalize_database_url("   ") is None
    assert normalize_database_url(None) is None


def test_settings_normalizes_database_and_alembic_urls() -> None:
    s = Settings(
        database_url="postgresql://u:p@pooler.example:6543/postgres?sslmode=require",
        alembic_database_url="postgres://u:p@direct.example:5432/postgres?sslmode=require",
        db_pool_mode="null",
        db_disable_prepared_statements=True,
    )
    assert s.database_url == "postgresql+psycopg://u:p@pooler.example:6543/postgres?sslmode=require"
    assert (
        s.alembic_database_url
        == "postgresql+psycopg://u:p@direct.example:5432/postgres?sslmode=require"
    )
    assert s.db_pool_mode == "null"
    assert s.db_disable_prepared_statements is True


def test_get_engine_queue_pool_mode_preserves_existing_kwargs() -> None:
    settings = Settings(
        database_url="postgresql://u:p@db.example:5432/app?sslmode=require",
        db_pool_mode="queue",
        db_pool_size=7,
        db_max_overflow=12,
        db_pool_timeout_seconds=25,
        db_pool_recycle_seconds=900,
        db_disable_prepared_statements=False,
    )
    get_engine.cache_clear()
    try:
        with (
            patch("app.db.session.get_settings", return_value=settings),
            patch("app.db.session.create_engine", return_value=MagicMock()) as mock_ce,
        ):
            get_engine()
            args, kwargs = mock_ce.call_args
            assert args[0] == "postgresql+psycopg://u:p@db.example:5432/app?sslmode=require"
            assert "poolclass" not in kwargs
            assert kwargs["pool_pre_ping"] is True
            assert kwargs["pool_size"] == 7
            assert kwargs["max_overflow"] == 12
            assert kwargs["pool_timeout"] == 25
            assert kwargs["pool_recycle"] == 900
            assert "connect_args" not in kwargs
    finally:
        get_engine.cache_clear()


def test_get_engine_null_pool_and_disable_prepared_statements() -> None:
    settings = Settings(
        database_url="postgres://u:p@pooler.example:6543/postgres?sslmode=require",
        db_pool_mode="null",
        db_disable_prepared_statements=True,
    )
    get_engine.cache_clear()
    try:
        with (
            patch("app.db.session.get_settings", return_value=settings),
            patch("app.db.session.create_engine", return_value=MagicMock()) as mock_ce,
        ):
            get_engine()
            args, kwargs = mock_ce.call_args
            assert args[0] == "postgresql+psycopg://u:p@pooler.example:6543/postgres?sslmode=require"
            assert kwargs["poolclass"] is NullPool
            assert "pool_size" not in kwargs
            assert "max_overflow" not in kwargs
            assert "pool_timeout" not in kwargs
            assert "pool_recycle" not in kwargs
            assert kwargs["connect_args"] == {"prepare_threshold": None}
    finally:
        get_engine.cache_clear()


def test_alembic_prefers_alembic_database_url_over_runtime_url() -> None:
    import importlib.util
    from pathlib import Path
    from types import ModuleType

    # Load alembic/env.py helper function logic safely without running online migrations
    fake_settings = Settings(
        database_url="postgresql://u:p@pooler.example:6543/postgres?sslmode=require",
        alembic_database_url="postgres://u:p@direct.example:5432/postgres?sslmode=require",
    )
    env_path = Path(__file__).resolve().parents[1] / "alembic" / "env.py"
    assert env_path.is_file()
    fake_context = ModuleType("alembic.context")
    fake_context.config = MagicMock(config_file_name=None)  # type: ignore[attr-defined]
    fake_context.is_offline_mode = lambda: True  # type: ignore[attr-defined]
    fake_context.configure = MagicMock()  # type: ignore[attr-defined]
    fake_context.begin_transaction = MagicMock()  # type: ignore[attr-defined]
    fake_context.run_migrations = MagicMock()  # type: ignore[attr-defined]

    with (
        patch("app.core.config.get_settings", return_value=fake_settings),
        patch.dict("sys.modules", {"alembic": ModuleType("alembic")}),
    ):
        import sys

        sys.modules["alembic"].context = fake_context  # type: ignore[attr-defined]
        spec = importlib.util.spec_from_file_location("test_alembic_env_mod", env_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert (
            mod.get_database_url()
            == "postgresql+psycopg://u:p@direct.example:5432/postgres?sslmode=require"
        )


def test_alembic_version_table_supports_long_revision_ids() -> None:
    """Verify alembic_version.version_num is >= VARCHAR(128) on SQLite and widens on PostgreSQL."""
    import importlib.util
    import re
    import sys
    from pathlib import Path
    from types import ModuleType

    from sqlalchemy import String, create_engine, inspect, text

    versions_dir = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    rev_ids: list[str] = []
    for path in sorted(versions_dir.glob("*.py")):
        match = re.search(
            r'^revision(?:\s*:\s*str)?\s*=\s*["\']([^"\']+)["\']',
            path.read_text(encoding="utf-8"),
            re.M,
        )
        if match:
            rev_ids.append(match.group(1))
    assert any(len(r) > 32 for r in rev_ids), "Expected at least one revision ID > 32 chars"
    assert all(len(r) <= 128 for r in rev_ids), "Revision ID exceeds VARCHAR(128)"

    env_path = Path(__file__).resolve().parents[1] / "alembic" / "env.py"
    fake_context = ModuleType("alembic.context")
    fake_context.config = MagicMock(config_file_name=None)  # type: ignore[attr-defined]
    fake_context.is_offline_mode = lambda: True  # type: ignore[attr-defined]
    fake_context.configure = MagicMock()  # type: ignore[attr-defined]
    fake_context.begin_transaction = MagicMock()  # type: ignore[attr-defined]
    fake_context.run_migrations = MagicMock()  # type: ignore[attr-defined]

    with patch.dict("sys.modules", {"alembic": ModuleType("alembic")}):
        sys.modules["alembic"].context = fake_context  # type: ignore[attr-defined]
        spec = importlib.util.spec_from_file_location("test_alembic_env_ver_mod", env_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

    # 1. SQLite fresh DB creates VARCHAR(128) and stores >32-char revision ID
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as conn:
            mod.ensure_alembic_version_table(conn)
            cols = inspect(conn).get_columns("alembic_version")
            assert len(cols) == 1
            assert cols[0]["name"] == "version_num"
            assert getattr(cols[0]["type"], "length", 0) >= 128
            longest = max(rev_ids, key=len)
            conn.execute(
                text("INSERT INTO alembic_version (version_num) VALUES (:v)"), {"v": longest}
            )
            saved = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert saved == longest
    finally:
        engine.dispose()

    # 2. PostgreSQL existing VARCHAR(32) table triggers non-destructive ALTER COLUMN widening
    fake_conn = MagicMock()
    fake_conn.dialect.name = "postgresql"
    fake_inspector = MagicMock()
    fake_inspector.has_table.return_value = True
    fake_inspector.get_columns.return_value = [{"name": "version_num", "type": String(32)}]
    with patch.object(mod, "inspect", return_value=fake_inspector):
        mod.ensure_alembic_version_table(fake_conn)
    fake_conn.execute.assert_called_once()
    sql_emitted = str(fake_conn.execute.call_args[0][0])
    assert "ALTER TABLE" in sql_emitted and "VARCHAR(128)" in sql_emitted
