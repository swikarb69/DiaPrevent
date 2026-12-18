"""Shared pytest configuration ensuring `backend/` is importable regardless of working directory."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


def pytest_configure(config: pytest.Config) -> None:
    """Register custom test markers without modifying root repository config."""
    config.addinivalue_line(
        "markers",
        "postgresql: requires DIAPREVENT_TEST_POSTGRES_URL pointing to a disposable PostgreSQL database",
    )
    config.addinivalue_line(
        "markers",
        "external_ai: requires DIAPREVENT_LIVE_LLM_TEST=1 and configured LLM_PROVIDER/LLM_API_KEY",
    )
