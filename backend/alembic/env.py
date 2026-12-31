"""Alembic migration environment configured for SQLAlchemy 2.x and env-based URLs."""

from logging.config import fileConfig

from sqlalchemy import (
    Column,
    Connection,
    MetaData,
    String,
    Table,
    engine_from_config,
    inspect,
    pool,
    text,
)

import app.models  # noqa: F401 — ensure all ORM models are registered on Base.metadata
from alembic import context
from app.core.config import get_settings, normalize_database_url
from app.db.base import Base

ALEMBIC_VERSION_TABLE = "alembic_version"
ALEMBIC_VERSION_NUM_LENGTH = 128


def ensure_alembic_version_table(
    connection: Connection,
    *,
    table_name: str = ALEMBIC_VERSION_TABLE,
    min_length: int = ALEMBIC_VERSION_NUM_LENGTH,
) -> None:
    """Ensure alembic_version.version_num is at least VARCHAR(128) on PostgreSQL & SQLite.

    Alembic defaults to VARCHAR(32), which truncates longer revision IDs such as
    '0010_phase8_quotation_service_location' (38 chars) on PostgreSQL.
    """
    inspector = inspect(connection)
    if not inspector.has_table(table_name):
        meta = MetaData()
        Table(
            table_name,
            meta,
            Column("version_num", String(min_length), primary_key=True, nullable=False),
        )
        meta.create_all(connection)
        return

    if connection.dialect.name == "postgresql":
        cols = inspector.get_columns(table_name)
        for col in cols:
            if col["name"] == "version_num":
                current_len = getattr(col["type"], "length", None)
                if current_len is not None and current_len < min_length:
                    connection.execute(
                        text(
                            f'ALTER TABLE "{table_name}" '
                            f"ALTER COLUMN version_num TYPE VARCHAR({min_length})"
                        )
                    )
                break

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    """Prefer ALEMBIC_DATABASE_URL (direct/session port 5432) over runtime DATABASE_URL."""
    settings = get_settings()
    alembic_url = normalize_database_url(settings.alembic_database_url)
    if alembic_url:
        return alembic_url
    runtime_url = normalize_database_url(settings.database_url)
    if runtime_url:
        return runtime_url
    raise RuntimeError(
        "Neither ALEMBIC_DATABASE_URL nor DATABASE_URL is configured before running Alembic."
    )


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_database_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        with connection.begin():
            ensure_alembic_version_table(connection)
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            version_table=ALEMBIC_VERSION_TABLE,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
