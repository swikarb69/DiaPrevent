"""Live PostgreSQL 16 integration suite exercising migrations, types, concurrency, and workflows.

Requires `DIAPREVENT_TEST_POSTGRES_URL` pointing to an isolated disposable PostgreSQL 16 database.
Never executes silently against SQLite or production databases.
"""

from __future__ import annotations

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.db.models import MVP_TABLE_NAMES
from app.db.models.assessment import AssessmentResult
from app.db.models.audit import AuditEvent
from app.db.models.auth import User
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"
REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_BUNDLE_DIR = REPO_ROOT / "artifacts" / "bundle"
REAL_MODEL_DIR = REPO_ROOT / "artifacts" / "phase3" / "xgboost" / "primary" / "C"

pytestmark = pytest.mark.postgresql


def _require_disposable_postgres_url() -> str:
    raw = (os.environ.get("DIAPREVENT_TEST_POSTGRES_URL") or "").strip()
    if not raw:
        pytest.skip(
            "DIAPREVENT_TEST_POSTGRES_URL is not set; live PostgreSQL 16 validation requires a disposable PostgreSQL database."
        )
    parsed = make_url(raw)
    if parsed.get_backend_name() != "postgresql":
        pytest.skip("DIAPREVENT_TEST_POSTGRES_URL must target PostgreSQL (never SQLite).")
    if parsed.drivername in {"postgresql", "postgres"}:
        parsed = parsed.set(drivername="postgresql+psycopg")
    return parsed.render_as_string(hide_password=False)


def _clean_public_schema(db_url: str) -> None:
    """Reset ONLY an explicitly designated disposable test schema before fresh migration checks."""
    engine = create_engine(db_url)
    try:
        with engine.begin() as conn:
            for table in (
                "coach_messages",
                "coach_conversations",
                "assessment_results",
                "assessments",
                "user_consents",
                "password_reset_tokens",
                "auth_sessions",
                "user_profiles",
                "audit_events",
                "users",
                "alembic_version",
            ):
                conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
    finally:
        engine.dispose()


def test_postgresql_16_full_mvp_workflows_types_and_concurrency() -> None:
    """Verify Alembic migrations, PG-native types, concurrent refresh race, rollback, and workflows."""
    db_url = _require_disposable_postgres_url()
    _clean_public_schema(db_url)

    try:
        alembic_cfg = Config(str(ALEMBIC_INI_PATH))
        alembic_cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(alembic_cfg, "head")

        bundle_dir = REAL_BUNDLE_DIR if REAL_BUNDLE_DIR.is_dir() else REAL_MODEL_DIR
        cfg = Settings(
            _env_file=None,
            APP_ENV="test",
            DATABASE_URL=db_url,
            JWT_SECRET_KEY="P" * 48,
            CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
            MODEL_BUNDLE_DIR=str(bundle_dir) if bundle_dir.is_dir() else None,
            AUTH_REFRESH_RATE_LIMIT_PER_MINUTE=50,
        )
        app = create_app(cfg)

        with TestClient(app) as client:
            # 1. PostgreSQL-native schema, column types, indexes, and foreign-key verification
            inspector = inspect(app.state.db.engine)
            assert set(MVP_TABLE_NAMES).issubset(set(inspector.get_table_names()))
            assess_cols = {c["name"]: str(c["type"]).upper() for c in inspector.get_columns("assessments")}
            assert "JSONB" in assess_cols["inputs_json"]
            assert "UUID" in assess_cols["id"]
            assess_fks = inspector.get_foreign_keys("assessments")
            assert any(fk.get("referred_table") == "users" for fk in assess_fks)
            assess_indexes = inspector.get_indexes("assessments")
            assert len(assess_indexes) >= 1

            # 2. Readiness probe reports available DB
            ready = client.get("/health/ready")
            assert ready.status_code == 200
            assert ready.json()["integrations"]["database"] == "available"

            # 3. Registration & case-insensitive unique email constraint on PostgreSQL
            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "PgUser@Example.EDU",
                    "password": "StrongPassphrase!2026",
                    "display_name": "PG Tester",
                    "is_adult_attested": True,
                    "diabetes_care_status": "none",
                    "consents": [
                        {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True},
                        {
                            "consent_type": "research_ml_disclaimer",
                            "policy_version": "2026.1",
                            "accepted": True,
                        },
                        {"consent_type": "ai_coach_disclaimer", "policy_version": "2026.1", "accepted": True},
                    ],
                },
            )
            assert reg.status_code == 201
            cookie_name = app.state.settings.REFRESH_COOKIE_NAME
            raw_refresh = client.cookies.get(cookie_name)
            assert raw_refresh is not None
            headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

            dup = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "pguser@example.edu",
                    "password": "StrongPassphrase!2026",
                    "is_adult_attested": True,
                    "diabetes_care_status": "none",
                    "consents": [
                        {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True}
                    ],
                },
            )
            assert dup.status_code == 409
            assert dup.json()["error"]["code"] == "EMAIL_EXISTS"

            # 4. Concurrent refresh race against PostgreSQL MVCC locking
            def _do_refresh() -> int:
                with TestClient(app) as local_client:
                    local_client.cookies.set(cookie_name, raw_refresh)
                    resp = local_client.post("/api/v1/auth/refresh")
                    return resp.status_code

            with ThreadPoolExecutor(max_workers=2) as pool:
                statuses = sorted(list(pool.map(lambda _: _do_refresh(), range(2))))
            assert statuses in ([200, 401], [401, 401])

            # Login fresh for remaining workflows
            login = client.post(
                "/api/v1/auth/login",
                json={"email": "pguser@example.edu", "password": "StrongPassphrase!2026"},
            )
            assert login.status_code == 200
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            # 5. ML Assessment persistence (JSONB + real model if bundle exists)
            assessment_id = None
            if app.state.ml_service.readiness_state == "available":
                assess = client.post(
                    "/api/v1/assessments",
                    headers=headers,
                    json={
                        "include_local_shap": True,
                        "inputs": {
                            "Smoker": 0,
                            "PhysActivity": 1,
                            "Fruits": 1,
                            "Veggies": 1,
                            "HvyAlcoholConsump": 0,
                            "HighBP": 1,
                            "HighChol": 0,
                            "CholCheck": 1,
                            "Stroke": 0,
                            "HeartDiseaseorAttack": 0,
                            "GenHlth": 3,
                            "MentHlth": 2,
                            "PhysHlth": 0,
                            "DiffWalk": 0,
                            "AnyHealthcare": 1,
                            "NoDocbcCost": 0,
                            "BMI": 28,
                            "Age": 7,
                            "Sex": 0,
                            "Education": 5,
                            "Income": 6,
                        },
                    },
                )
                assert assess.status_code == 201
                assessment_id = assess.json()["assessment_id"]
                fetched = client.get(f"/api/v1/assessments/{assessment_id}", headers=headers)
                assert fetched.status_code == 200
                assert fetched.json()["assessment_id"] == assessment_id
                with app.state.db.session() as session:
                    saved = session.execute(
                        select(AssessmentResult).where(
                            AssessmentResult.assessment_id == uuid.UUID(assessment_id)
                        )
                    ).scalar_one()
                    assert 0.0 <= saved.predicted_probability <= 1.0

            # 6. Coach conversation & emergency persistence (JSONB citations)
            conv = client.post(
                "/api/v1/coach/conversations",
                headers=headers,
                json={"assessment_id": assessment_id, "title": "PG Coach Test"},
            )
            assert conv.status_code == 201
            emerg = client.post(
                f"/api/v1/coach/conversations/{conv.json()['id']}/messages",
                headers=headers,
                json={"content": "I have chest pain right now."},
            )
            assert emerg.status_code == 200
            assert emerg.json()["message"]["emergency_triggered"] is True

            # 6b. Owner-scoped authorization blocks a second PostgreSQL user from reading assessment or coach data
            other_reg = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "other-pg@example.edu",
                    "password": "StrongPassphrase!2026",
                    "is_adult_attested": True,
                    "diabetes_care_status": "none",
                    "consents": [
                        {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True}
                    ],
                },
            )
            assert other_reg.status_code == 201
            other_headers = {"Authorization": f"Bearer {other_reg.json()['access_token']}"}
            if assessment_id is not None:
                assert (
                    client.get(f"/api/v1/assessments/{assessment_id}", headers=other_headers).status_code
                    == 404
                )
            assert (
                client.get(
                    f"/api/v1/coach/conversations/{conv.json()['id']}", headers=other_headers
                ).status_code
                == 404
            )
            assert (
                client.request(
                    "DELETE",
                    "/api/v1/privacy/account",
                    headers=other_headers,
                    json={"password": "StrongPassphrase!2026"},
                ).status_code
                == 204
            )

            # 7. Transaction rollback integrity check on CHECK constraint violation
            with app.state.db.session() as session:
                with pytest.raises(IntegrityError):
                    session.execute(
                        text(
                            "INSERT INTO users (id, email, password_hash, is_active) "
                            "VALUES (:id, 'pguser@example.edu', 'hash', true)"
                        ),
                        {"id": uuid.uuid4()},
                    )
                    session.commit()
                session.rollback()

            # 8. Account deletion cascade & anonymized audit trail
            del_resp = client.request(
                "DELETE",
                "/api/v1/privacy/account",
                headers=headers,
                json={"password": "StrongPassphrase!2026"},
            )
            assert del_resp.status_code == 204

            with app.state.db.session() as session:
                assert session.execute(select(User)).scalars().all() == []
                del_events = (
                    session.execute(select(AuditEvent).where(AuditEvent.event_type == "account_deleted"))
                    .scalars()
                    .all()
                )
                assert len(del_events) == 2
                assert all(evt.user_id is None for evt in del_events)
    finally:
        _clean_public_schema(db_url)
