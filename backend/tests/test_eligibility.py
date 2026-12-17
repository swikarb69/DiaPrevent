"""Authoritative server-side eligibility and pathway tests across cohort and consent rules."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient

from app.api.dependencies.auth import (
    AuthenticatedUser,
    CoachAuthorizedUser,
    get_coach_authorized_user,
    get_eligible_assessment_user,
)
from app.core.config import Settings
from app.main import create_app

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"


def _app_with_probe_routes(tmp_path: Path):
    db_file = tmp_path / "eligibility_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=db_url,
        JWT_SECRET_KEY="E" * 48,
        CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
    )
    app = create_app(cfg)

    probe_router = APIRouter(prefix="/api/v1/_test-probes")

    @probe_router.get("/ml-gate")
    def _ml_gate(current: AuthenticatedUser = Depends(get_eligible_assessment_user)):
        return {"eligible": True, "user_id": str(current.user.id)}

    @probe_router.get("/coach-gate")
    def _coach_gate(current: CoachAuthorizedUser = Depends(get_coach_authorized_user)):
        return {"eligible": True, "pathway": current.pathway}

    app.include_router(probe_router)
    return app


def _register(
    client: TestClient,
    *,
    email: str,
    is_adult: bool,
    care_status: str,
    consents: list[dict[str, object]],
) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassphrase!2026",
            "display_name": "Tester",
            "is_adult_attested": is_adult,
            "diabetes_care_status": care_status,
            "consents": consents,
        },
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.parametrize(
    ("is_adult", "care_status", "expected_code", "expected_pathway"),
    [
        (False, "none", "PEDIATRIC_ASSESSMENT_BLOCKED", "pediatric_blocked"),
        (False, "unsure", "PEDIATRIC_ASSESSMENT_BLOCKED", "pediatric_blocked"),
        (True, "unsure", "CARE_STATUS_CLARIFICATION_REQUIRED", "status_clarification_educational"),
        (True, "prediabetes", "KNOWN_PREDIABETES_PATHWAY", "prediabetes_support"),
        (True, "diagnosed_type2", "DIAGNOSED_USER_PATHWAY", "diagnosed_support"),
        (True, "diagnosed_type1", "DIAGNOSED_USER_PATHWAY", "diagnosed_support"),
        (True, "diagnosed_gestational", "DIAGNOSED_USER_PATHWAY", "diagnosed_support"),
        (True, "diagnosed_other", "DIAGNOSED_USER_PATHWAY", "diagnosed_support"),
    ],
)
def test_ml_gate_blocks_all_ineligible_cohorts_even_with_consents(
    tmp_path: Path,
    is_adult: bool,
    care_status: str,
    expected_code: str,
    expected_pathway: str,
) -> None:
    """Ineligible cohorts (<18, unsure, prediabetes, diagnosed) receive structured 403 blocks."""
    app = _app_with_probe_routes(tmp_path)
    with TestClient(app) as client:
        headers = _register(
            client,
            email=f"cohort_{is_adult}_{care_status}@example.edu",
            is_adult=is_adult,
            care_status=care_status,
            consents=[
                {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True},
                {"consent_type": "research_ml_disclaimer", "policy_version": "2026.1", "accepted": True},
            ],
        )

        gate = client.get("/api/v1/_test-probes/ml-gate", headers=headers)
        assert gate.status_code == 403
        err = gate.json()["error"]
        assert err["code"] == expected_code
        assert err["details"]["pathway"] == expected_pathway


def test_ml_gate_enforces_consent_grant_and_revocation_in_real_time(tmp_path: Path) -> None:
    """Eligible adult requires active privacy_policy + research_ml_disclaimer; revocation re-blocks."""
    app = _app_with_probe_routes(tmp_path)
    with TestClient(app) as client:
        headers = _register(
            client,
            email="consent.gate@example.edu",
            is_adult=True,
            care_status="none",
            consents=[
                {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True}
            ],
        )

        blocked = client.get("/api/v1/_test-probes/ml-gate", headers=headers)
        assert blocked.status_code == 403
        assert blocked.json()["error"]["code"] == "MISSING_REQUIRED_CONSENT"
        assert blocked.json()["error"]["details"]["missing_consents"] == ["research_ml_disclaimer"]

        # Grant research ML consent -> allowed
        r1 = client.post(
            "/api/v1/privacy/consents",
            headers=headers,
            json={"consent_type": "research_ml_disclaimer", "policy_version": "2026.1", "accepted": True},
        )
        assert r1.status_code == 201
        allowed = client.get("/api/v1/_test-probes/ml-gate", headers=headers)
        assert allowed.status_code == 200
        assert allowed.json()["eligible"] is True

        # Revoke research ML consent -> immediately blocked
        r2 = client.post(
            "/api/v1/privacy/consents",
            headers=headers,
            json={"consent_type": "research_ml_disclaimer", "policy_version": "2026.1", "accepted": False},
        )
        assert r2.status_code == 201
        reblocked = client.get("/api/v1/_test-probes/ml-gate", headers=headers)
        assert reblocked.status_code == 403
        assert reblocked.json()["error"]["code"] == "MISSING_REQUIRED_CONSENT"


def test_coach_gate_requires_ai_coach_disclaimer_and_routes_pathway(tmp_path: Path) -> None:
    """AI Coach gate requires ai_coach_disclaimer and permits educational pathways."""
    app = _app_with_probe_routes(tmp_path)
    with TestClient(app) as client:
        headers = _register(
            client,
            email="coach.unsure@example.edu",
            is_adult=True,
            care_status="unsure",
            consents=[
                {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True}
            ],
        )

        blocked = client.get("/api/v1/_test-probes/coach-gate", headers=headers)
        assert blocked.status_code == 403
        assert blocked.json()["error"]["code"] == "MISSING_COACH_CONSENT"

        r1 = client.post(
            "/api/v1/privacy/consents",
            headers=headers,
            json={"consent_type": "ai_coach_disclaimer", "policy_version": "2026.1", "accepted": True},
        )
        assert r1.status_code == 201
        allowed = client.get("/api/v1/_test-probes/coach-gate", headers=headers)
        assert allowed.status_code == 200
        assert allowed.json()["pathway"] == "status_clarification_educational"
