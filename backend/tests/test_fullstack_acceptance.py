"""Full-stack MVP acceptance audit covering complete lifecycle across Phases 5.1-5.7."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.db.models.audit import AuditEvent
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import select

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"
REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_BUNDLE_DIR = REPO_ROOT / "artifacts" / "bundle"
REAL_MODEL_DIR = REPO_ROOT / "artifacts" / "phase3" / "xgboost" / "primary" / "C"


class _AcceptanceStubLLM:
    def __init__(self) -> None:
        self.provider_name = "acceptance_stub"

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        assert "alex.mvp@example.edu" not in user_prompt
        assert "predicted_probability" not in user_prompt
        return (
            "Your saved assessment reflects patterns from cross-sectional adult BRFSS survey data. "
            "Discussing standard HbA1c or fasting plasma glucose testing with a clinician is the "
            "appropriate way to clarify personal glycemic status."
        )


def test_complete_mvp_user_journey_and_isolation_audit(tmp_path: Path) -> None:
    """Verify full lifecycle: register -> consents -> assessment -> coach -> profile -> export -> delete."""
    if not REAL_MODEL_DIR.is_dir():
        pytest.skip("Real Phase 3 XGBoost Primary C artifacts absent.")

    db_file = tmp_path / "mvp_acceptance.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    bundle = REAL_BUNDLE_DIR if REAL_BUNDLE_DIR.is_dir() else REAL_MODEL_DIR
    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=db_url,
        JWT_SECRET_KEY="Z" * 48,
        CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
        MODEL_BUNDLE_DIR=str(bundle),
    )
    app = create_app(cfg)
    app.state.llm_client = _AcceptanceStubLLM()

    with TestClient(app) as client:
        # 1. Health readiness confirms live DB & verified ML bundle
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["integrations"] == {"database": "available", "ml_inference": "available"}

        # 2. Register with privacy_policy only (ML & Coach not auto-granted)
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "alex.mvp@example.edu",
                "password": "StrongPassphrase!2026",
                "display_name": "Alex MVP",
                "is_adult_attested": True,
                "diabetes_care_status": "none",
                "consents": [
                    {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True}
                ],
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # 3. Dashboard shows honest empty state & missing ML consent
        dash0 = client.get("/api/v1/dashboard/summary", headers=headers).json()
        assert dash0["total_assessments"] == 0
        assert dash0["latest_assessment"] is None
        assert dash0["eligible_for_research_ml"] is False

        # 4. Grant research ML consent -> run 21-item assessment
        assert (
            client.post(
                "/api/v1/privacy/consents",
                headers=headers,
                json={"consent_type": "research_ml_disclaimer", "policy_version": "2026.1", "accepted": True},
            ).status_code
            == 201
        )
        assess = client.post(
            "/api/v1/assessments",
            headers=headers,
            json={
                "include_local_shap": True,
                "height_cm": 175.0,
                "weight_kg": 86.0,
                "inputs": {
                    "Smoker": 1,
                    "PhysActivity": 0,
                    "Fruits": 1,
                    "Veggies": 1,
                    "HvyAlcoholConsump": 0,
                    "HighBP": 1,
                    "HighChol": 1,
                    "CholCheck": 1,
                    "Stroke": 0,
                    "HeartDiseaseorAttack": 0,
                    "GenHlth": 4,
                    "MentHlth": 3,
                    "PhysHlth": 5,
                    "DiffWalk": 0,
                    "AnyHealthcare": 1,
                    "NoDocbcCost": 0,
                    "BMI": 28,
                    "Age": 8,
                    "Sex": 1,
                    "Education": 5,
                    "Income": 6,
                },
            },
        )
        assert assess.status_code == 201
        assert "predicted_probability" not in json.dumps(assess.json())
        assessment_id = assess.json()["assessment_id"]

        # 5. Grant AI Coach consent -> start thread -> normal prompt & emergency red flag
        assert (
            client.post(
                "/api/v1/privacy/consents",
                headers=headers,
                json={"consent_type": "ai_coach_disclaimer", "policy_version": "2026.1", "accepted": True},
            ).status_code
            == 201
        )
        conv = client.post(
            "/api/v1/coach/conversations",
            headers=headers,
            json={"assessment_id": assessment_id, "title": "MVP Checkup"},
        )
        assert conv.status_code == 201
        conv_id = conv.json()["id"]

        normal = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "What tests should I discuss with my doctor?"},
        )
        assert normal.status_code == 200
        assert len(normal.json()["message"]["citations"]) >= 1

        emerg = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "I suddenly have chest pain and shortness of breath."},
        )
        assert emerg.status_code == 200
        assert emerg.json()["message"]["emergency_triggered"] is True

        # 6. Switching care status to 'unsure' immediately re-blocks ML endpoint; then reset to 'none' & revoke consent
        assert (
            client.patch(
                "/api/v1/profile",
                headers=headers,
                json={"diabetes_care_status": "unsure"},
            ).status_code
            == 200
        )
        sample_inputs = {
            "Smoker": 0,
            "PhysActivity": 1,
            "Fruits": 1,
            "Veggies": 1,
            "HvyAlcoholConsump": 0,
            "HighBP": 0,
            "HighChol": 0,
            "CholCheck": 1,
            "Stroke": 0,
            "HeartDiseaseorAttack": 0,
            "GenHlth": 2,
            "MentHlth": 0,
            "PhysHlth": 0,
            "DiffWalk": 0,
            "AnyHealthcare": 1,
            "NoDocbcCost": 0,
            "BMI": 24,
            "Age": 5,
            "Sex": 0,
            "Education": 5,
            "Income": 6,
        }
        reblocked = client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"inputs": sample_inputs},
        )
        assert reblocked.status_code == 403
        assert reblocked.json()["error"]["code"] == "CARE_STATUS_CLARIFICATION_REQUIRED"

        assert (
            client.patch(
                "/api/v1/profile",
                headers=headers,
                json={"diabetes_care_status": "none"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/privacy/consents",
                headers=headers,
                json={
                    "consent_type": "research_ml_disclaimer",
                    "policy_version": "2026.1",
                    "accepted": False,
                },
            ).status_code
            == 201
        )
        revoked_block = client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"inputs": sample_inputs},
        )
        assert revoked_block.status_code == 403
        assert revoked_block.json()["error"]["code"] == "MISSING_REQUIRED_CONSENT"

        # 7. Password reset via DevEmailSink revokes existing sessions and allows login with new password
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
        assert (
            client.post(
                "/api/v1/auth/password-reset/request",
                json={"email": "alex.mvp@example.edu"},
            ).status_code
            == 202
        )
        dispatched = app.state.email_sink.latest_for_email("alex.mvp@example.edu")
        assert dispatched is not None
        assert (
            client.post(
                "/api/v1/auth/password-reset/confirm",
                json={"token": dispatched.raw_token, "new_password": "UpdatedPassphrase!2026"},
            ).status_code
            == 200
        )
        relogin = client.post(
            "/api/v1/auth/login",
            json={"email": "alex.mvp@example.edu", "password": "UpdatedPassphrase!2026"},
        )
        assert relogin.status_code == 200
        headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}

        # 8. Export JSON includes profile, consents, assessments, and coach turns without secrets
        exported = client.get("/api/v1/privacy/export", headers=headers)
        assert exported.status_code == 200
        exp_data = exported.json()
        assert len(exp_data["assessments"]) == 1
        assert len(exp_data["coach_conversations"]) == 1
        assert len(exp_data["consents"]) == 4
        assert "password_hash" not in exported.text

        # 9. Delete account cleanly with updated password confirmation
        deleted = client.request(
            "DELETE",
            "/api/v1/privacy/account",
            headers=headers,
            json={"password": "UpdatedPassphrase!2026"},
        )
        assert deleted.status_code == 204
        assert client.get("/api/v1/profile", headers=headers).status_code == 401

    with app.state.db.session() as session:
        del_events = (
            session.execute(select(AuditEvent).where(AuditEvent.event_type == "account_deleted"))
            .scalars()
            .all()
        )
        assert len(del_events) == 1
        assert del_events[0].user_id is None
