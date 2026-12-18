"""Tests for production settings enforcement, schema hiding, and HTTP security headers."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import ValidationError


def test_production_requires_postgresql_database_url() -> None:
    """Production settings fail closed when DATABASE_URL is missing or uses SQLite."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="P" * 48,
        )

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            APP_ENV="production",
            DATABASE_URL="sqlite:///./prod.db",
            JWT_SECRET_KEY="P" * 48,
        )


def test_production_disables_openapi_and_emits_security_headers() -> None:
    """Production FastAPI hides OpenAPI/docs and adds strict security & no-store headers."""
    prod_settings = Settings(
        _env_file=None,
        APP_ENV="production",
        DATABASE_URL="postgresql://user:SuperSecret!@localhost:5432/diaprevent",
        JWT_SECRET_KEY="P" * 48,
        CORS_ALLOWED_ORIGINS=["https://app.diaprevent.example"],
    )
    app = create_app(settings=prod_settings)

    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404

        live = client.get("/health/live")
        assert live.status_code == 200
        assert live.headers["X-Content-Type-Options"] == "nosniff"
        assert live.headers["X-Frame-Options"] == "DENY"
        assert live.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert live.headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"
        assert live.headers["Cross-Origin-Opener-Policy"] == "same-origin"
        assert live.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"

        api_health = client.get("/api/v1/health/live")
        assert api_health.status_code == 200
        assert api_health.headers["Cache-Control"] == "no-store"
        assert api_health.headers["Pragma"] == "no-cache"
        assert api_health.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"


def test_development_omits_hsts_while_retaining_api_no_store() -> None:
    """Local HTTP development avoids HSTS lock-in while still protecting `/api/v1` caching."""
    dev_settings = Settings(_env_file=None, APP_ENV="development")
    app = create_app(settings=dev_settings)

    with TestClient(app) as client:
        assert client.get("/openapi.json").status_code == 200
        api_health = client.get("/api/v1/health/live")
        assert api_health.status_code == 200
        assert "Strict-Transport-Security" not in api_health.headers
        assert api_health.headers["Cache-Control"] == "no-store"
        assert api_health.headers["X-Content-Type-Options"] == "nosniff"
