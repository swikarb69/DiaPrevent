"""API foundation tests covering startup lifespan, health probes, CORS, prefixing, and errors."""

from __future__ import annotations

from app.core.config import Settings
from app.core.exceptions import AppError
from app.main import create_app
from fastapi import APIRouter
from fastapi.testclient import TestClient


def test_app_lifespan_and_root_health_endpoints() -> None:
    """Lifespan initializes state cleanly and `/health/live` and `/health/ready` respond honestly."""
    cfg = Settings(_env_file=None, APP_ENV="test")
    app = create_app(settings=cfg)

    with TestClient(app) as client:
        assert app.state.initialized is True

        live_resp = client.get("/health/live")
        assert live_resp.status_code == 200
        assert live_resp.json() == {
            "status": "alive",
            "service": "DiaPrevent API",
            "version": "0.1.0",
            "environment": "test",
        }
        assert live_resp.headers["X-Request-ID"].startswith("req_")

        ready_resp = client.get("/health/ready")
        assert ready_resp.status_code == 200
        assert ready_resp.json() == {
            "status": "initialized",
            "app_initialized": True,
            "service": "DiaPrevent API",
            "version": "0.1.0",
            "integrations": {
                "database": "not_configured",
                "ml_inference": "not_configured",
            },
        }

    assert app.state.initialized is False


def test_readiness_with_configured_available_and_unavailable_database(tmp_path) -> None:
    """`/health/ready` reports `available` on live SQLite and `503 unavailable` when DB cannot connect."""
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    db_file = Path(tmp_path) / "ready_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    ok_app = create_app(Settings(_env_file=None, APP_ENV="test", DATABASE_URL=db_url))
    with TestClient(ok_app) as client:
        assert client.get("/health/live").status_code == 200
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "initialized"
        assert ready.json()["integrations"] == {
            "database": "available",
            "ml_inference": "not_configured",
        }

    bad_path = Path(tmp_path) / "missing_dir" / "unreachable.db"
    bad_url = f"sqlite:///{bad_path.as_posix()}"
    bad_app = create_app(Settings(_env_file=None, APP_ENV="test", DATABASE_URL=bad_url))
    with TestClient(bad_app) as client:
        # Liveness must stay 200 even if database is unreachable
        assert client.get("/health/live").status_code == 200
        unready = client.get("/health/ready")
        assert unready.status_code == 503
        body = unready.json()
        assert body["status"] == "unavailable"
        assert body["integrations"] == {
            "database": "unavailable",
            "ml_inference": "not_configured",
        }
        assert "missing_dir" not in unready.text
        assert "sqlite" not in unready.text


def test_api_v1_prefix_routing_configuration() -> None:
    """Versioned router mounts cleanly under custom `API_V1_PREFIX` without hardcoding `/api/v1`."""
    cfg = Settings(_env_file=None, APP_ENV="test", API_V1_PREFIX="/api/v2")
    app = create_app(settings=cfg)

    with TestClient(app) as client:
        v2_live = client.get("/api/v2/health/live")
        assert v2_live.status_code == 200
        assert v2_live.json()["status"] == "alive"

        v1_live = client.get("/api/v1/health/live")
        assert v1_live.status_code == 404
        err = v1_live.json()["error"]
        assert err["code"] == "NOT_FOUND"
        assert err["request_id"].startswith("req_")


def test_cors_allows_configured_origin_and_blocks_unknown_origin() -> None:
    """Configured frontend origin receives CORS headers while unapproved origins are not echoed."""
    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
    )
    app = create_app(settings=cfg)

    with TestClient(app) as client:
        allowed_resp = client.get(
            "/health/live",
            headers={"Origin": "http://localhost:5173"},
        )
        assert allowed_resp.status_code == 200
        assert allowed_resp.headers.get("access-control-allow-origin") == "http://localhost:5173"

        blocked_resp = client.get(
            "/health/live",
            headers={"Origin": "https://evil.example.com"},
        )
        assert blocked_resp.status_code == 200
        assert "access-control-allow-origin" not in blocked_resp.headers


def test_centralized_error_envelope_consistency() -> None:
    """Custom AppError, validation errors, and unhandled 500s return sanitized standard JSON."""
    cfg = Settings(_env_file=None, APP_ENV="test")
    app = create_app(settings=cfg)

    probe_router = APIRouter()

    @probe_router.get("/_test/app-error")
    async def _raise_app_error() -> None:
        raise AppError(
            status_code=403,
            code="SAMPLE_FORBIDDEN",
            message="Restricted sample route.",
            details={"reason": "policy"},
        )

    @probe_router.get("/_test/validation/{item_id}")
    async def _validate_item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    @probe_router.get("/_test/crash")
    async def _crash() -> None:
        raise RuntimeError("sensitive internal detail must not leak")

    app.include_router(probe_router)

    with TestClient(app, raise_server_exceptions=False) as client:
        r_app = client.get("/_test/app-error", headers={"X-Request-ID": "req_custom_01"})
        assert r_app.status_code == 403
        assert r_app.json() == {
            "error": {
                "code": "SAMPLE_FORBIDDEN",
                "message": "Restricted sample route.",
                "details": {"reason": "policy"},
                "request_id": "req_custom_01",
            }
        }

        r_val = client.get("/_test/validation/not-an-int")
        assert r_val.status_code == 422
        val_body = r_val.json()["error"]
        assert val_body["code"] == "VALIDATION_ERROR"
        assert isinstance(val_body["details"], list) and len(val_body["details"]) == 1

        r_500 = client.get("/_test/crash")
        assert r_500.status_code == 500
        err_500 = r_500.json()["error"]
        assert err_500["code"] == "INTERNAL_SERVER_ERROR"
        assert err_500["details"] is None
        assert "sensitive internal detail" not in r_500.text


def test_integrations_health_endpoint_reports_non_secret_states() -> None:
    """`/health/integrations` reports honest provider states for DB, ML, LLM, and Email."""
    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        LLM_PROVIDER="gemini",
        LLM_API_KEY="AIza-fake-test-key",
        EMAIL_PROVIDER="smtp",
        SMTP_HOST="smtp.gmail.com",
        SMTP_PORT=587,
        SMTP_USERNAME="mailer@gmail.com",
        SMTP_PASSWORD="secret-app-password",
        SMTP_FROM_EMAIL="mailer@gmail.com",
        SMTP_USE_TLS=True,
    )
    app = create_app(settings=cfg)
    with TestClient(app) as client:
        resp = client.get("/health/integrations")
        assert resp.status_code == 200
        body = resp.json()
        assert body == {
            "database": "not_configured",
            "ml_inference": "not_configured",
            "llm_coach": {"provider": "gemini", "status": "available"},
            "email_delivery": {"provider": "smtp", "status": "available"},
        }
        assert "AIza-fake-test-key" not in resp.text
        assert "secret-app-password" not in resp.text
