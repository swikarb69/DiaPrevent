"""Tests for Phase 5.3 password-reset workflow, SHA-256 hashing, single-use, and dev sink."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.core.security import hash_token_sha256
from app.db.models.auth import AuthSession, PasswordResetToken
from app.main import create_app
from app.services.password_reset_service import DeferredProductionEmailSink, DevEmailSink
from fastapi.testclient import TestClient
from sqlalchemy import select

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"


def _migrated_app(tmp_path: Path, **setting_overrides: object):
    db_file = tmp_path / "reset_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    params = {
        "_env_file": None,
        "APP_ENV": "test",
        "DATABASE_URL": db_url,
        "JWT_SECRET_KEY": "R" * 48,
        "AUTH_RESET_RATE_LIMIT_PER_MINUTE": 50,
    }
    params.update(setting_overrides)
    return create_app(Settings(**params))  # type: ignore[arg-type]


def _reg_body(email: str) -> dict[str, object]:
    return {
        "email": email,
        "password": "InitialStrongPass!2026",
        "is_adult_attested": True,
        "diabetes_care_status": "none",
        "consents": [{"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True}],
    }


def test_password_reset_enumeration_protection_hashing_and_session_revocation(tmp_path: Path) -> None:
    """Reset stores SHA-256 hash only, revokes sessions on confirm, and rejects reuse/weak passwords."""
    app = _migrated_app(tmp_path)
    assert isinstance(app.state.email_sink, DevEmailSink)
    cookie_name = app.state.settings.REFRESH_COOKIE_NAME

    with TestClient(app) as client:
        reg = client.post("/api/v1/auth/register", json=_reg_body("reset.user@example.edu"))
        assert reg.status_code == 201
        pre_reset_refresh = client.cookies.get(cookie_name)
        assert pre_reset_refresh is not None

        # Unknown email returns identical generic 202 without creating token rows
        r_unknown = client.post("/api/v1/auth/password-reset/request", json={"email": "unknown@example.edu"})
        r_known = client.post("/api/v1/auth/password-reset/request", json={"email": "RESET.USER@example.edu"})
        assert r_unknown.status_code == 202
        assert r_known.status_code == 202
        assert r_unknown.json() == r_known.json()
        assert "raw_token" not in r_known.text

        dispatched = app.state.email_sink.latest_for_email("reset.user@example.edu")
        assert dispatched is not None
        raw_token = dispatched.raw_token
        assert len(raw_token) >= 40

        with app.state.db.session() as session:
            tokens = session.execute(select(PasswordResetToken)).scalars().all()
            assert len(tokens) == 1
            assert tokens[0].token_hash == hash_token_sha256(raw_token)
            assert tokens[0].token_hash != raw_token
            assert tokens[0].used_at is None

        # Weak new password fails 422 BEFORE consuming the valid reset token
        r_weak = client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": raw_token, "new_password": "short"},
        )
        assert r_weak.status_code == 422
        assert r_weak.json()["error"]["code"] == "WEAK_PASSWORD"

        # Valid confirm succeeds, consumes token, updates password, revokes all active sessions
        r_confirm = client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": raw_token, "new_password": "NewStrongPassphrase!2026"},
        )
        assert r_confirm.status_code == 200

        # Token cannot be reused
        r_reuse = client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": raw_token, "new_password": "AnotherStrongPass!2026"},
        )
        assert r_reuse.status_code == 400
        assert r_reuse.json()["error"]["code"] == "INVALID_OR_EXPIRED_TOKEN"

        # Old password rejected, new password accepted
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "reset.user@example.edu", "password": "InitialStrongPass!2026"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "reset.user@example.edu", "password": "NewStrongPassphrase!2026"},
            ).status_code
            == 200
        )

        # Pre-reset refresh token was revoked when password reset completed
        client.cookies.set(cookie_name, pre_reset_refresh)
        assert client.post("/api/v1/auth/refresh").status_code == 401
        with app.state.db.session() as session:
            pre_sess = session.execute(
                select(AuthSession).where(
                    AuthSession.refresh_token_hash == hash_token_sha256(pre_reset_refresh)
                )
            ).scalar_one()
            assert pre_sess.revoked_at is not None


def test_expired_and_invalid_reset_tokens_rejected(tmp_path: Path) -> None:
    """Expired and bogus reset tokens return 400 INVALID_OR_EXPIRED_TOKEN."""
    app = _migrated_app(tmp_path)
    with TestClient(app) as client:
        assert client.post("/api/v1/auth/register", json=_reg_body("expreset@example.edu")).status_code == 201
        assert (
            client.post(
                "/api/v1/auth/password-reset/request", json={"email": "expreset@example.edu"}
            ).status_code
            == 202
        )

        dispatched = app.state.email_sink.latest_for_email("expreset@example.edu")
        assert dispatched is not None
        raw_token = dispatched.raw_token

        with app.state.db.session() as session:
            row = session.execute(select(PasswordResetToken)).scalar_one()
            row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            session.commit()

        r_exp = client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": raw_token, "new_password": "ValidPassword!2026"},
        )
        assert r_exp.status_code == 400
        assert r_exp.json()["error"]["code"] == "INVALID_OR_EXPIRED_TOKEN"

        r_bogus = client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": "X" * 44, "new_password": "ValidPassword!2026"},
        )
        assert r_bogus.status_code == 400
        assert r_bogus.json()["error"]["code"] == "INVALID_OR_EXPIRED_TOKEN"


def test_production_env_disables_dev_email_sink() -> None:
    """Production configuration never uses DevEmailSink and exposes zero reset tokens."""
    prod_cfg = Settings(
        _env_file=None,
        APP_ENV="production",
        DATABASE_URL="postgresql+psycopg://user:SuperSecret!@localhost:5432/diaprevent",
        JWT_SECRET_KEY="P" * 48,
    )
    prod_app = create_app(prod_cfg)
    assert isinstance(prod_app.state.email_sink, DeferredProductionEmailSink)
    assert not isinstance(prod_app.state.email_sink, DevEmailSink)
    prod_app.state.db.dispose()
