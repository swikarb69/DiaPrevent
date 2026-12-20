"""Tests for production settings enforcement, schema hiding, and HTTP security headers."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.rate_limit import InMemoryRateLimiter, extract_client_ip
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request


def _mock_request(*, client_host: str | None, xff: str | None, trusted_proxy_count: int) -> Request:
    class _DummyState:
        pass

    class _DummyApp:
        def __init__(self) -> None:
            self.state = _DummyState()
            self.state.settings = Settings(
                _env_file=None,
                APP_ENV="test",
                TRUSTED_PROXY_COUNT=trusted_proxy_count,
            )

    headers: list[tuple[bytes, bytes]] = []
    if xff is not None:
        headers.append((b"x-forwarded-for", xff.encode("ascii")))

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": headers,
        "client": (client_host, 12345) if client_host is not None else None,
        "app": _DummyApp(),
    }
    return Request(scope)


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
        assert live.headers["Cache-Control"] == "no-store"
        assert live.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"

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


def test_trusted_proxy_ip_extraction_and_bounded_rate_limiter() -> None:
    """XFF parsing stays opt-in/bounded and rate limiter memory stays strictly bounded."""
    req_untrusted = _mock_request(
        client_host="10.0.0.2",
        xff="9.9.9.9, 198.51.100.42",
        trusted_proxy_count=0,
    )
    assert extract_client_ip(req_untrusted) == "10.0.0.2"

    req_trusted_1 = _mock_request(
        client_host="10.0.0.2",
        xff="9.9.9.9, garbage, 198.51.100.42",
        trusted_proxy_count=1,
    )
    assert extract_client_ip(req_trusted_1) == "198.51.100.42"

    req_trusted_2 = _mock_request(
        client_host="10.0.0.2",
        xff="9.9.9.9, 203.0.113.10, 198.51.100.42",
        trusted_proxy_count=2,
    )
    assert extract_client_ip(req_trusted_2) == "203.0.113.10"

    limiter = InMemoryRateLimiter(max_keys=3)
    for i in range(10):
        limiter.check_limit(bucket="login", key=f"198.51.100.{i}", max_requests=2, window_seconds=60)
    assert len(limiter._events) <= 3

    limiter.check_limit(bucket="login", key="198.51.100.9", max_requests=2, window_seconds=60)
    with pytest.raises(AppError) as exc_info:
        limiter.check_limit(bucket="login", key="198.51.100.9", max_requests=2, window_seconds=60)
    assert exc_info.value.status_code == 429


def test_request_body_size_limit_rejects_oversized_payload_413() -> None:
    """Oversized payloads fail closed with 413 PAYLOAD_TOO_LARGE before JSON parsing."""
    cfg = Settings(_env_file=None, APP_ENV="test", MAX_REQUEST_BODY_BYTES=4096)
    app = create_app(settings=cfg)

    with TestClient(app) as client:
        oversized = {"email": "a@example.edu", "password": "A" * 5000}
        resp = client.post("/api/v1/auth/login", json=oversized)
        assert resp.status_code == 413
        body = resp.json()
        assert body["error"]["code"] == "PAYLOAD_TOO_LARGE"
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers.get("X-Request-ID")


def test_production_csrf_requires_origin_or_referer_on_cookie_routes() -> None:
    """Production cookie-authenticated POST routes reject missing Origin/Referer headers."""
    prod_settings = Settings(
        _env_file=None,
        APP_ENV="production",
        DATABASE_URL="postgresql://user:SuperSecret!@localhost:5432/diaprevent",
        JWT_SECRET_KEY="P" * 48,
        CORS_ALLOWED_ORIGINS=["https://app.diaprevent.example"],
        FRONTEND_BASE_URL="https://web.diaprevent.example",
    )
    app = create_app(settings=prod_settings)

    with TestClient(app) as client:
        r_missing_refresh = client.post("/api/v1/auth/refresh")
        assert r_missing_refresh.status_code == 403
        assert r_missing_refresh.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        r_missing_logout = client.post("/api/v1/auth/logout")
        assert r_missing_logout.status_code == 403
        assert r_missing_logout.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        # Allowlisted FRONTEND_BASE_URL origin passes CSRF check (fails on missing token -> 401)
        r_allowed_origin = client.post(
            "/api/v1/auth/refresh",
            headers={"Origin": "https://web.diaprevent.example"},
        )
        assert r_allowed_origin.status_code == 401
