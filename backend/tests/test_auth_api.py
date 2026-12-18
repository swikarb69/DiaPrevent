"""API integration and security tests for registration, login, refresh, logout, and rate limits."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.api.dependencies.auth import AuthenticatedUser, get_current_user
from app.core.config import Settings
from app.core.security import create_access_token, hash_token_sha256
from app.db.models.audit import AuditEvent
from app.db.models.auth import AuthSession, User, UserConsent
from app.main import create_app
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient
from sqlalchemy import select

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"


def _migrated_app(tmp_path: Path, **setting_overrides: object):
    db_file = tmp_path / "auth_api_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    params = {
        "_env_file": None,
        "APP_ENV": "test",
        "DATABASE_URL": db_url,
        "JWT_SECRET_KEY": "T" * 48,
        "CORS_ALLOWED_ORIGINS": ["http://localhost:5173"],
    }
    params.update(setting_overrides)
    cfg = Settings(**params)  # type: ignore[arg-type]
    return create_app(cfg)


def _register_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "email": "  Alice.Researcher@Example.EDU ",
        "password": "StrongPassphrase!2026",
        "display_name": "Alice",
        "is_adult_attested": True,
        "diabetes_care_status": "none",
        "consents": [{"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True}],
    }
    payload.update(overrides)
    return payload


def test_registration_success_normalization_and_no_auto_research_consent(tmp_path: Path) -> None:
    """Registration normalizes email, hashes password, avoids auto-granting research consent."""
    app = _migrated_app(tmp_path)
    with TestClient(app) as client:
        resp = client.post("/api/v1/auth/register", json=_register_payload())
        assert resp.status_code == 201
        body = resp.json()
        assert body["user"]["email"] == "alice.researcher@example.edu"
        assert body["user"]["pathway"] == "adult_assessment"
        assert body["token_type"] == "bearer"
        assert body["expires_in_sec"] == 900
        assert "password_hash" not in resp.text
        assert "StrongPassphrase!2026" not in resp.text
        assert app.state.settings.REFRESH_COOKIE_NAME in client.cookies

    with app.state.db.session() as session:
        user = session.execute(select(User)).scalar_one()
        assert user.email == "alice.researcher@example.edu"
        assert user.password_hash.startswith("$argon2id$")

        consents = session.execute(select(UserConsent).where(UserConsent.user_id == user.id)).scalars().all()
        assert len(consents) == 1
        assert consents[0].consent_type == "privacy_policy"
        assert consents[0].accepted is True

        events = session.execute(select(AuditEvent.event_type)).scalars().all()
        assert "user_registered" in events
        assert "session_created" in events


def test_registration_validation_duplicate_and_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Duplicate email, missing privacy consent, weak password, and mid-tx errors behave safely."""
    app = _migrated_app(tmp_path, AUTH_REGISTER_RATE_LIMIT_PER_MINUTE=50)
    with TestClient(app) as client:
        # Missing privacy_policy consent -> 422 MISSING_CONSENT
        r_missing_consent = client.post("/api/v1/auth/register", json=_register_payload(consents=[]))
        assert r_missing_consent.status_code == 422
        assert r_missing_consent.json()["error"]["code"] == "MISSING_CONSENT"

        # Weak password -> 422 WEAK_PASSWORD
        r_weak_pw = client.post("/api/v1/auth/register", json=_register_payload(password="short"))
        assert r_weak_pw.status_code == 422
        assert r_weak_pw.json()["error"]["code"] == "WEAK_PASSWORD"

        # Invalid email -> 422 VALIDATION_ERROR
        r_bad_email = client.post("/api/v1/auth/register", json=_register_payload(email="not-an-email"))
        assert r_bad_email.status_code == 422

        # Mid-transaction failure leaves zero orphaned user rows
        def _boom(*_args, **_kwargs):
            raise RuntimeError("simulated token failure")

        monkeypatch.setattr("app.services.auth_service.issue_session_tokens", _boom)
        with TestClient(app, raise_server_exceptions=False) as err_client:
            r_fail = err_client.post(
                "/api/v1/auth/register", json=_register_payload(email="rollback@example.edu")
            )
            assert r_fail.status_code == 500

    with app.state.db.session() as session:
        assert session.execute(select(User)).scalars().all() == []

    monkeypatch.undo()
    with TestClient(app) as client:
        assert (
            client.post("/api/v1/auth/register", json=_register_payload(email="dup@example.edu")).status_code
            == 201
        )
        r_dup = client.post("/api/v1/auth/register", json=_register_payload(email="DUP@example.edu"))
        assert r_dup.status_code == 409
        assert r_dup.json()["error"]["code"] == "EMAIL_EXISTS"


def test_login_generic_failures_and_inactive_user(tmp_path: Path) -> None:
    """Login succeeds for valid user and returns identical generic 401 on wrong password/email/inactive."""
    app = _migrated_app(tmp_path, AUTH_LOGIN_RATE_LIMIT_PER_MINUTE=50)
    with TestClient(app) as client:
        reg = client.post("/api/v1/auth/register", json=_register_payload(email="loginuser@example.edu"))
        assert reg.status_code == 201

        ok = client.post(
            "/api/v1/auth/login",
            json={"email": "LOGINUSER@example.edu", "password": "StrongPassphrase!2026"},
        )
        assert ok.status_code == 200
        assert ok.json()["user"]["email"] == "loginuser@example.edu"

        bad_pw = client.post(
            "/api/v1/auth/login",
            json={"email": "loginuser@example.edu", "password": "WrongPassword!2026"},
        )
        unknown = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.edu", "password": "WrongPassword!2026"},
        )
        assert bad_pw.status_code == 401
        assert unknown.status_code == 401
        assert bad_pw.json()["error"]["code"] == unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"
        assert bad_pw.json()["error"]["message"] == unknown.json()["error"]["message"]

        # Deactivate user cleanly
        with app.state.db.session() as session:
            u = session.execute(select(User).where(User.email == "loginuser@example.edu")).scalar_one()
            u.is_active = False
            session.commit()

        inactive = client.post(
            "/api/v1/auth/login",
            json={"email": "loginuser@example.edu", "password": "StrongPassphrase!2026"},
        )
        assert inactive.status_code == 401
        assert inactive.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_refresh_rotation_reuse_detection_expiry_and_csrf_origin(tmp_path: Path) -> None:
    """Refresh rotates tokens, detects reuse by revoking the whole family, and checks Origin."""
    app = _migrated_app(tmp_path, AUTH_REFRESH_RATE_LIMIT_PER_MINUTE=50)
    cookie_name = app.state.settings.REFRESH_COOKIE_NAME

    with TestClient(app) as client:
        reg = client.post("/api/v1/auth/register", json=_register_payload(email="rotate@example.edu"))
        assert reg.status_code == 201
        token_1 = client.cookies.get(cookie_name)
        assert token_1 is not None

        # CSRF bad origin rejected
        client.cookies.clear()
        client.cookies.set(cookie_name, token_1)
        r_csrf = client.post(
            "/api/v1/auth/refresh",
            headers={"Origin": "https://evil.example.com"},
        )
        assert r_csrf.status_code == 403
        assert r_csrf.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        # CSRF bad Referer without Origin rejected as well
        client.cookies.clear()
        client.cookies.set(cookie_name, token_1)
        r_ref_csrf = client.post(
            "/api/v1/auth/refresh",
            headers={"Referer": "https://evil.example.com/attack"},
        )
        assert r_ref_csrf.status_code == 403
        assert r_ref_csrf.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        # Valid refresh with allowlisted Referer rotates token_1 -> token_2
        client.cookies.clear()
        client.cookies.set(cookie_name, token_1)
        r_rot = client.post(
            "/api/v1/auth/refresh",
            headers={"Referer": "http://localhost:5173/dashboard"},
        )
        assert r_rot.status_code == 200
        token_2 = r_rot.cookies.get(cookie_name)
        assert token_2 is not None and token_2 != token_1

        # Reuse attack with revoked token_1 -> 401 & revokes token_2's entire family!
        client.cookies.clear()
        client.cookies.set(cookie_name, token_1)
        r_reuse = client.post("/api/v1/auth/refresh")
        assert r_reuse.status_code == 401
        assert r_reuse.json()["error"]["code"] == "TOKEN_REVOKED_OR_EXPIRED"

        # Legitimate token_2 is now ALSO rejected because the family was revoked!
        client.cookies.clear()
        client.cookies.set(cookie_name, token_2)
        r_after_family_revoke = client.post("/api/v1/auth/refresh")
        assert r_after_family_revoke.status_code == 401

        # Login again & backdate session expiration -> rejected as expired
        client.cookies.clear()
        r_login2 = client.post(
            "/api/v1/auth/login",
            json={"email": "rotate@example.edu", "password": "StrongPassphrase!2026"},
        )
        token_3 = r_login2.cookies.get(cookie_name)
        assert token_3 is not None
        with app.state.db.session() as session:
            sess = session.execute(
                select(AuthSession).where(AuthSession.refresh_token_hash == hash_token_sha256(token_3))
            ).scalar_one()
            sess.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
            session.commit()

        client.cookies.clear()
        client.cookies.set(cookie_name, token_3)
        r_exp = client.post("/api/v1/auth/refresh")
        assert r_exp.status_code == 401


def test_concurrent_refresh_race_prevents_double_rotation(tmp_path: Path) -> None:
    """Two simultaneous refreshes using one token cannot both mint active rotated sessions."""
    app = _migrated_app(tmp_path, AUTH_REFRESH_RATE_LIMIT_PER_MINUTE=50)
    cookie_name = app.state.settings.REFRESH_COOKIE_NAME

    with TestClient(app) as client:
        assert (
            client.post("/api/v1/auth/register", json=_register_payload(email="race@example.edu")).status_code
            == 201
        )
        raw_token = client.cookies.get(cookie_name)
        assert raw_token is not None

    def _hit_refresh() -> int:
        with TestClient(app) as c:
            c.cookies.set(cookie_name, raw_token)
            resp = c.post("/api/v1/auth/refresh")
            return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_hit_refresh)
        f2 = pool.submit(_hit_refresh)
        statuses = sorted([f1.result(), f2.result()])

    # Never allow both concurrent refresh attempts to succeed (at most one 200; the other gets 401)
    assert statuses.count(200) <= 1
    assert 401 in statuses


def test_logout_revokes_session_and_is_idempotent(tmp_path: Path) -> None:
    """Logout revokes refresh session, prevents future refresh, and succeeds idempotently."""
    app = _migrated_app(tmp_path)
    cookie_name = app.state.settings.REFRESH_COOKIE_NAME

    with TestClient(app) as client:
        reg = client.post("/api/v1/auth/register", json=_register_payload(email="logout@example.edu"))
        access_tok = reg.json()["access_token"]
        refresh_tok = client.cookies.get(cookie_name)
        assert refresh_tok is not None

        client.cookies.set(cookie_name, refresh_tok)
        r1 = client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {access_tok}"},
        )
        assert r1.status_code == 204

        # Repeated logout with already-revoked cookie succeeds idempotently
        client.cookies.set(cookie_name, refresh_tok)
        r2 = client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {access_tok}"},
        )
        assert r2.status_code == 204

        # Refresh fails after logout
        client.cookies.set(cookie_name, refresh_tok)
        r_refresh = client.post("/api/v1/auth/refresh")
        assert r_refresh.status_code == 401


def test_protected_dependency_rejects_bad_tokens_and_prevents_user_spoofing(tmp_path: Path) -> None:
    """`get_current_user` extracts identity solely from verified Bearer JWT."""
    app = _migrated_app(tmp_path)
    test_router = APIRouter()

    @test_router.post("/_test/protected")
    def _protected(
        body: dict[str, object],
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> dict[str, str]:
        # Even if client passes spoofed user_id in JSON, identity matches verified JWT subject
        return {
            "authenticated_user_id": str(current_user.user.id),
            "ignored_spoofed_id": str(body.get("user_id", "")),
        }

    app.include_router(test_router)

    with TestClient(app) as client:
        reg = client.post("/api/v1/auth/register", json=_register_payload(email="dep@example.edu"))
        real_uid = reg.json()["user"]["id"]
        valid_tok = reg.json()["access_token"]

        assert client.post("/_test/protected", json={}).status_code == 401
        assert (
            client.post("/_test/protected", json={}, headers={"Authorization": "Basic abc"}).status_code
            == 401
        )
        assert (
            client.post(
                "/_test/protected", json={}, headers={"Authorization": "Bearer bad.jwt.tok"}
            ).status_code
            == 401
        )

        expired_tok, _ = create_access_token(
            user_id=app.state.db.session_factory().execute(select(User.id)).scalar_one(),
            settings=app.state.settings,
            expires_delta=timedelta(seconds=-5),
        )
        assert (
            client.post(
                "/_test/protected", json={}, headers={"Authorization": f"Bearer {expired_tok}"}
            ).status_code
            == 401
        )

        ok = client.post(
            "/_test/protected",
            json={"user_id": "00000000-0000-0000-0000-000000000999"},
            headers={"Authorization": f"Bearer {valid_tok}"},
        )
        assert ok.status_code == 200
        assert ok.json()["authenticated_user_id"] == real_uid


def test_login_rate_limiting_and_zero_secret_logging(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Excessive login attempts return 429 RATE_LIMITED and logs never leak secrets/passwords."""
    app = _migrated_app(tmp_path, AUTH_LOGIN_RATE_LIMIT_PER_MINUTE=3)
    secret_pw = "UniqueSecretPass!2026"

    with caplog.at_level(logging.INFO, logger="diaprevent"):
        with TestClient(app) as client:
            reg = client.post(
                "/api/v1/auth/register", json=_register_payload(email="limit@example.edu", password=secret_pw)
            )
            assert reg.status_code == 201
            access_tok = reg.json()["access_token"]
            refresh_tok = client.cookies.get(app.state.settings.REFRESH_COOKIE_NAME)

            for _ in range(3):
                r = client.post(
                    "/api/v1/auth/login", json={"email": "limit@example.edu", "password": "wrong"}
                )
                assert r.status_code == 401

            blocked = client.post(
                "/api/v1/auth/login", json={"email": "limit@example.edu", "password": "wrong"}
            )
            assert blocked.status_code == 429
            assert blocked.json()["error"]["code"] == "RATE_LIMITED"
            assert "Retry-After" in blocked.headers

    combined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert secret_pw not in combined_logs
    assert access_tok not in combined_logs
    assert (refresh_tok or "") not in combined_logs
