"""Disposable backend server launcher for isolated Playwright browser E2E runs."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
BUNDLE_DIR = REPO_ROOT / "artifacts" / "bundle"


def main() -> int:
    port = int(os.environ.get("E2E_BACKEND_PORT", "8000"))
    frontend_port = int(os.environ.get("E2E_FRONTEND_PORT", "5173"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_file = Path(tmpdir) / "e2e_browser.db"
        db_url = f"sqlite:///{db_file.as_posix()}"

        alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        alembic_cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(alembic_cfg, "head")

        os.environ.update(
            {
                "APP_ENV": "development",
                "DATABASE_URL": db_url,
                "JWT_SECRET_KEY": "E2E" + "B" * 45,
                "MODEL_BUNDLE_DIR": str(BUNDLE_DIR),
                "LLM_PROVIDER": "none",
                "CORS_ALLOWED_ORIGINS": (
                    f'["http://localhost:{frontend_port}","http://127.0.0.1:{frontend_port}"]'
                ),
                "AUTH_LOGIN_RATE_LIMIT_PER_MINUTE": "500",
                "AUTH_REGISTER_RATE_LIMIT_PER_MINUTE": "500",
                "AUTH_REFRESH_RATE_LIMIT_PER_MINUTE": "500",
                "AUTH_RESET_RATE_LIMIT_PER_MINUTE": "500",
                "ASSESSMENT_RATE_LIMIT_PER_HOUR": "500",
                "COACH_RATE_LIMIT_PER_HOUR": "500",
            }
        )

        if str(BACKEND_DIR) not in sys.path:
            sys.path.insert(0, str(BACKEND_DIR))

        uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
