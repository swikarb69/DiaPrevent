"""SQLAlchemy engine creation, session lifecycle management, and FastAPI dependency."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from fastapi import Request, status
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, mask_database_url
from app.core.exceptions import AppError


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """Ensure SQLite enforces foreign key constraints (`ON DELETE CASCADE` / `SET NULL`)."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def normalize_postgres_driver_url(database_url: str) -> str:
    """Normalize `postgres://` or `postgresql://` URLs to use `psycopg` v3 cleanly."""
    parsed = make_url(database_url)
    if parsed.get_backend_name() == "postgresql" and parsed.drivername in {"postgresql", "postgres"}:
        parsed = parsed.set(drivername="postgresql+psycopg")
    return parsed.render_as_string(hide_password=False)


def create_db_engine(
    database_url: str,
    *,
    echo: bool = False,
    pool_size: int = 5,
    max_overflow: int = 10,
    pool_timeout: int = 30,
    pool_recycle: int = 300,
) -> Engine:
    """Create a configured SQLAlchemy Engine without eagerly opening a DB connection."""
    normalized_url = normalize_postgres_driver_url(database_url)
    parsed = make_url(normalized_url)
    backend = parsed.get_backend_name()

    if backend == "sqlite":
        engine_kwargs: dict[str, Any] = {
            "echo": echo,
            "connect_args": {"check_same_thread": False, "timeout": 15.0},
        }
        if parsed.database in (None, "", ":memory:"):
            engine_kwargs["poolclass"] = StaticPool
        engine = create_engine(normalized_url, **engine_kwargs)
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
        return engine

    return create_engine(
        normalized_url,
        echo=echo,
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_timeout=pool_timeout,
        pool_recycle=pool_recycle,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a SQLAlchemy 2.0 sessionmaker bound to the provided Engine."""
    return sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )


class DatabaseManager:
    """Encapsulates SQLAlchemy Engine and session factory lifecycle."""

    def __init__(self, settings: Settings) -> None:
        if not settings.DATABASE_URL:
            raise ValueError("DatabaseManager requires a non-empty DATABASE_URL.")
        self.masked_target = mask_database_url(settings.DATABASE_URL)
        self.backend_name = make_url(settings.DATABASE_URL).get_backend_name()
        self.engine = create_db_engine(
            settings.DATABASE_URL,
            echo=settings.DB_ECHO,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_timeout=settings.DB_POOL_TIMEOUT,
            pool_recycle=settings.DB_POOL_RECYCLE_SECONDS,
        )
        self.session_factory = create_session_factory(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a managed SQLAlchemy session with automatic rollback on failure."""
        db_session = self.session_factory()
        try:
            yield db_session
        except Exception:
            db_session.rollback()
            raise
        finally:
            db_session.close()

    def check_connectivity(self) -> bool:
        """Verify live database connectivity using a lightweight `SELECT 1` probe."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            return False

    def dispose(self) -> None:
        """Close pooled database connections cleanly on application shutdown."""
        self.engine.dispose()


def get_db(request: Request) -> Iterator[Session]:
    """FastAPI dependency yielding a scoped SQLAlchemy Session when DB is configured."""
    db_manager = getattr(request.app.state, "db", None)
    if not isinstance(db_manager, DatabaseManager):
        raise AppError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATABASE_NOT_CONFIGURED",
            message="Database is not configured for this runtime.",
        )

    session = db_manager.session_factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
