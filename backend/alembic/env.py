"""Alembic migration environment configured from DiaPrevent application settings."""

from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy.engine import Connection

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import app.db.models  # noqa: E402, F401 - register all MVP tables on Base.metadata
from app.core.config import Settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import create_db_engine, normalize_postgres_driver_url  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def resolve_database_url() -> str:
    """Resolve database URL from Alembic config override or application Settings."""
    override_url = (config.get_main_option("sqlalchemy.url") or "").strip()
    if override_url:
        return normalize_postgres_driver_url(override_url)
    x_args = context.get_x_argument(as_dictionary=True)
    x_url = (x_args.get("db_url") or "").strip()
    if x_url:
        return normalize_postgres_driver_url(x_url)
    settings = Settings()
    if settings.DATABASE_URL_UNPOOLED:
        return normalize_postgres_driver_url(settings.DATABASE_URL_UNPOOLED)
    if settings.DATABASE_URL:
        return normalize_postgres_driver_url(settings.DATABASE_URL)
    raise RuntimeError(
        "DATABASE_URL or DATABASE_URL_UNPOOLED must be configured (via environment, .env, or -x db_url=...) before running Alembic."
    )


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode without opening a live DBAPI connection."""
    url = resolve_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Execute migrations within an active database connection."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using the DiaPrevent engine factory."""
    url = resolve_database_url()
    connectable = create_db_engine(url)

    try:
        with connectable.connect() as connection:
            do_run_migrations(connection)
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
