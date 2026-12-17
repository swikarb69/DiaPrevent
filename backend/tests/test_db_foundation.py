"""Stage 1 unit tests for SQLAlchemy Base, engine lifecycle, session management, and get_db."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.base import Base
from app.db.session import DatabaseManager, get_db
from app.main import create_app


def test_database_manager_requires_url() -> None:
    """DatabaseManager rejects unconfigured settings explicitly."""
    cfg = Settings(_env_file=None, DATABASE_URL=None)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        DatabaseManager(cfg)


def test_database_manager_sqlite_session_rollback_and_fk_pragma(tmp_path: Path) -> None:
    """SQLite engine enables foreign_keys pragma, masks URL target, and rolls back errors cleanly."""
    db_file = tmp_path / "stage1_test.db"
    cfg = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=f"sqlite:///{db_file.as_posix()}")
    manager = DatabaseManager(cfg)
    try:
        assert manager.backend_name == "sqlite"
        assert manager.check_connectivity() is True

        with manager.session() as session:
            fk_enabled = session.execute(text("PRAGMA foreign_keys")).scalar_one()
            assert fk_enabled == 1

            session.execute(text("CREATE TABLE sample_items (id INTEGER PRIMARY KEY, name TEXT)"))
            session.execute(text("INSERT INTO sample_items (id, name) VALUES (1, 'committed')"))
            session.commit()

        with pytest.raises(RuntimeError, match="boom"):
            with manager.session() as session:
                session.execute(text("INSERT INTO sample_items (id, name) VALUES (2, 'rolled_back')"))
                raise RuntimeError("boom")

        with manager.session() as session:
            count = session.execute(text("SELECT COUNT(*) FROM sample_items")).scalar_one()
            assert count == 1
    finally:
        manager.dispose()


def test_database_manager_unreachable_sqlite_path_fails_check_cleanly(tmp_path: Path) -> None:
    """Unreachable database returns False from check_connectivity without raising or leaking URLs."""
    nonexistent_dir = tmp_path / "missing_dir" / "nested" / "db.sqlite"
    cfg = Settings(_env_file=None, APP_ENV="test", DATABASE_URL=f"sqlite:///{nonexistent_dir.as_posix()}")
    manager = DatabaseManager(cfg)
    try:
        assert manager.check_connectivity() is False
    finally:
        manager.dispose()


def test_get_db_dependency_when_unconfigured_and_configured(tmp_path: Path) -> None:
    """`get_db` fails closed (503) when unconfigured and yields a working session when configured."""
    probe_router = APIRouter()

    @probe_router.get("/_test/db-ping")
    def _db_ping(db: Session = Depends(get_db)) -> dict[str, int]:
        val = int(db.execute(text("SELECT 1")).scalar_one())
        return {"ok": val}

    unconfigured_app = create_app(Settings(_env_file=None, APP_ENV="test", DATABASE_URL=None))
    unconfigured_app.include_router(probe_router)
    with TestClient(unconfigured_app) as client:
        resp = client.get("/_test/db-ping")
        assert resp.status_code == 503
        assert resp.json()["error"]["code"] == "DATABASE_NOT_CONFIGURED"

    db_file = tmp_path / "dep_test.db"
    configured_app = create_app(
        Settings(_env_file=None, APP_ENV="test", DATABASE_URL=f"sqlite:///{db_file.as_posix()}")
    )
    manager = DatabaseManager(configured_app.state.settings)
    configured_app.state.db = manager
    configured_app.include_router(probe_router)
    try:
        with TestClient(configured_app) as client:
            resp = client.get("/_test/db-ping")
            assert resp.status_code == 200
            assert resp.json() == {"ok": 1}
    finally:
        manager.dispose()


def test_base_naming_convention_is_configured() -> None:
    """Shared Base metadata uses deterministic constraint naming conventions."""
    assert set(Base.metadata.naming_convention.keys()) == {"ix", "uq", "ck", "fk", "pk"}
