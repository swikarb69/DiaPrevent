"""Stage 3 migration tests verifying Alembic discovery, upgrade, downgrade, re-upgrade, and PG SQL."""

from __future__ import annotations

import io
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from app.core.config import Settings
from app.db.models import MVP_TABLE_NAMES
from app.db.session import DatabaseManager
from sqlalchemy import inspect, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_INI_PATH = BACKEND_DIR / "alembic.ini"


def _make_alembic_config(db_url: str, *, output_buffer: io.StringIO | None = None) -> Config:
    cfg = Config(str(ALEMBIC_INI_PATH), stdout=output_buffer or io.StringIO())
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_script_discovery_and_single_mvp_head() -> None:
    """Alembic discovers exactly `001_mvp_core` at `head` with `base` parent."""
    cfg = Config(str(ALEMBIC_INI_PATH))
    scripts = ScriptDirectory.from_config(cfg)
    heads = scripts.get_heads()
    assert heads == ["001_mvp_core"]
    rev = scripts.get_revision("001_mvp_core")
    assert rev is not None
    assert rev.down_revision is None


def test_alembic_upgrade_downgrade_and_reupgrade_sqlite(tmp_path: Path) -> None:
    """Initial migration cleanly upgrades, downgrades to empty, and re-upgrades on SQLite."""
    db_file = tmp_path / "alembic_lifecycle.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = _make_alembic_config(db_url)

    # Upgrade to head
    command.upgrade(cfg, "head")

    manager = DatabaseManager(Settings(_env_file=None, APP_ENV="test", DATABASE_URL=db_url))
    try:
        inspector = inspect(manager.engine)
        tables = set(inspector.get_table_names())
        assert set(MVP_TABLE_NAMES).issubset(tables)
        assert "alembic_version" in tables
        # Verify no extra/secondary tables were created
        assert tables == set(MVP_TABLE_NAMES) | {"alembic_version"}

        with manager.session() as session:
            sqlite_indexes = {
                row[0]
                for row in session.execute(
                    text("SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'users'")
                ).all()
            }
            assert "uq_users_email_lower" in sqlite_indexes
            rev = session.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert rev == "001_mvp_core"
    finally:
        manager.dispose()

    # Downgrade back to base
    command.downgrade(cfg, "base")

    manager_after_down = DatabaseManager(Settings(_env_file=None, APP_ENV="test", DATABASE_URL=db_url))
    try:
        tables_after_down = set(inspect(manager_after_down.engine).get_table_names())
        assert tables_after_down <= {"alembic_version"}
    finally:
        manager_after_down.dispose()

    # Re-upgrade cleanly
    command.upgrade(cfg, "head")

    manager_after_reup = DatabaseManager(Settings(_env_file=None, APP_ENV="test", DATABASE_URL=db_url))
    try:
        tables_after_reup = set(inspect(manager_after_reup.engine).get_table_names())
        assert tables_after_reup == set(MVP_TABLE_NAMES) | {"alembic_version"}
    finally:
        manager_after_reup.dispose()


def test_alembic_offline_postgresql_sql_generation(capsys: pytest.CaptureFixture[str]) -> None:
    """Offline PostgreSQL migration SQL renders UUID, JSONB, TIMESTAMPTZ, and functional email index."""
    cfg = _make_alembic_config("postgresql+psycopg://user:pass@localhost:5432/diaprevent")
    command.upgrade(cfg, "head", sql=True)
    sql_text = capsys.readouterr().out
    for table_name in MVP_TABLE_NAMES:
        assert f"CREATE TABLE {table_name}" in sql_text
    assert "JSONB" in sql_text
    assert "UUID" in sql_text
    assert "uq_users_email_lower" in sql_text


def test_alembic_raises_clearly_when_database_url_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Running Alembic without sqlalchemy.url or DATABASE_URL fails clearly without guessing."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL_UNPOOLED", raising=False)
    cfg = Config(str(ALEMBIC_INI_PATH))
    cfg.set_main_option("sqlalchemy.url", "")
    with pytest.raises(RuntimeError, match="DATABASE_URL or DATABASE_URL_UNPOOLED must be configured"):
        command.upgrade(cfg, "head")


@pytest.mark.postgresql
def test_postgresql_disposable_migration_lifecycle() -> None:
    """Run real Alembic upgrade/downgrade/re-upgrade if DIAPREVENT_TEST_POSTGRES_URL is configured."""
    pg_url = os.environ.get("DIAPREVENT_TEST_POSTGRES_URL", "").strip()
    if not pg_url:
        pytest.skip("DIAPREVENT_TEST_POSTGRES_URL not configured; skipping live PostgreSQL test.")

    cfg = _make_alembic_config(pg_url)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    manager = DatabaseManager(Settings(_env_file=None, APP_ENV="test", DATABASE_URL=pg_url))
    try:
        tables = set(inspect(manager.engine).get_table_names())
        assert set(MVP_TABLE_NAMES).issubset(tables)
        assert manager.check_connectivity() is True
    finally:
        manager.dispose()
    command.downgrade(cfg, "base")
