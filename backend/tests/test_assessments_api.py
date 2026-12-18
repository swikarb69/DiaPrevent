"""End-to-end API tests for assessments, eligibility, validation, SHAP, history, and dashboard."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.db.models.assessment import AssessmentResult
from app.main import create_app
from app.services.ml_service import (
    EXPECTED_MODEL_JOBLIB_SHA256,
    MLInferenceService,
)
from fastapi.testclient import TestClient
from sqlalchemy import select

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"
REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_MODEL_DIR = REPO_ROOT / "artifacts" / "phase3" / "xgboost" / "primary" / "C"
REAL_BUNDLE_DIR = REPO_ROOT / "artifacts" / "bundle"


def _create_test_app(
    tmp_path: Path,
    *,
    bundle_dir: Path | None = None,
    assessment_rate_limit: int = 20,
):
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "assessments_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    selected_bundle = bundle_dir
    if selected_bundle is None:
        if REAL_BUNDLE_DIR.is_dir():
            selected_bundle = REAL_BUNDLE_DIR
        elif REAL_MODEL_DIR.is_dir():
            selected_bundle = REAL_MODEL_DIR

    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=db_url,
        JWT_SECRET_KEY="A" * 48,
        CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
        MODEL_BUNDLE_DIR=str(selected_bundle) if selected_bundle is not None else None,
        ASSESSMENT_RATE_LIMIT_PER_HOUR=assessment_rate_limit,
    )
    return create_app(cfg)


def _register_user(
    client: TestClient,
    *,
    email: str,
    is_adult: bool = True,
    care_status: str = "none",
    include_ml_consent: bool = True,
) -> dict[str, str]:
    consents = [
        {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True},
    ]
    if include_ml_consent:
        consents.append(
            {"consent_type": "research_ml_disclaimer", "policy_version": "2026.1", "accepted": True}
        )
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassphrase!2026",
            "display_name": "Research User",
            "is_adult_attested": is_adult,
            "diabetes_care_status": care_status,
            "consents": consents,
        },
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _valid_inputs(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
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
    }
    data.update(overrides)
    return data


def test_assessment_schema_and_dashboard_empty_state(tmp_path: Path) -> None:
    """Schema returns ordered 21 features; dashboard renders honest empty state before runs."""
    app = _create_test_app(tmp_path)
    with TestClient(app) as client:
        headers = _register_user(client, email="schema.dash@example.edu")

        schema_resp = client.get("/api/v1/assessments/schema", headers=headers)
        assert schema_resp.status_code == 200
        schema_data = schema_resp.json()
        assert schema_data["num_features"] == 21
        assert [f["name"] for f in schema_data["features"]][:5] == [
            "Smoker",
            "PhysActivity",
            "Fruits",
            "Veggies",
            "HvyAlcoholConsump",
        ]
        assert schema_data["features"][-1]["name"] == "Income"

        dash = client.get("/api/v1/dashboard/summary", headers=headers)
        assert dash.status_code == 200
        dash_data = dash.json()
        assert dash_data["pathway"] == "adult_assessment"
        assert dash_data["total_assessments"] == 0
        assert dash_data["latest_assessment"] is None
        assert dash_data["recent_assessments"] == []
        assert dash_data["secondary_extensions_enabled"] is False


def test_assessment_end_to_end_qualified_output_history_isolation_and_no_probability_leak(
    tmp_path: Path,
) -> None:
    """Eligible adult submits 21 items, stores probability internally, returns qualified band only."""
    if not REAL_MODEL_DIR.is_dir():
        pytest.skip("Real Phase 3 XGBoost Primary C artifacts absent in workspace.")

    app = _create_test_app(tmp_path)
    with TestClient(app) as client:
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["integrations"]["ml_inference"] == "available"

        headers_a = _register_user(client, email="alice.ml@example.edu")
        headers_b = _register_user(client, email="bob.ml@example.edu")

        submit = client.post(
            "/api/v1/assessments",
            headers=headers_a,
            json={
                "include_local_shap": True,
                "height_cm": 170.0,
                "weight_kg": 81.0,
                "inputs": _valid_inputs(),
            },
        )
        assert submit.status_code == 201, submit.text
        created = submit.json()
        assessment_id = created["assessment_id"]
        result = created["result"]

        # Verify U3 compliance: never expose predicted_probability in response
        assert "predicted_probability" not in json.dumps(created)
        assert result["model_family"] == "xgboost"
        assert result["config_id"] == "xgb_d5_lr0.05_unweighted"
        assert result["experiment_id"] == "C"
        assert result["artifact_sha256"] == EXPECTED_MODEL_JOBLIB_SHA256
        assert result["result_tier"] in {
            "below_research_operating_points",
            "research_screening_band",
            "research_balanced_band",
        }
        assert result["research_operating_points"]["tau_screen"] == 0.16
        assert result["research_operating_points"]["tau_f1"] == 0.23
        assert "prediabetes" in result["combined_class_explanation"].lower()
        assert "rule out" in result["non_reassurance_notice"].lower()

        if REAL_BUNDLE_DIR.is_dir():
            assert result["shap_explanation"] is not None
            assert result["shap_explanation"]["output_scale"] == "log_odds_raw"

        # Verify owner history & detail
        hist = client.get("/api/v1/assessments", headers=headers_a)
        assert hist.status_code == 200
        assert hist.json()["total"] == 1
        assert hist.json()["items"][0]["assessment_id"] == assessment_id

        detail_a = client.get(f"/api/v1/assessments/{assessment_id}", headers=headers_a)
        assert detail_a.status_code == 200
        assert detail_a.json()["inputs"]["BMI"] == 28
        assert "predicted_probability" not in json.dumps(detail_a.json())

        # Cross-user BOLA/IDOR test: user B gets 404 NOT_FOUND and empty list
        hist_b = client.get("/api/v1/assessments", headers=headers_b)
        assert hist_b.status_code == 200
        assert hist_b.json()["total"] == 0
        detail_b = client.get(f"/api/v1/assessments/{assessment_id}", headers=headers_b)
        assert detail_b.status_code == 404
        assert detail_b.json()["error"]["code"] == "NOT_FOUND"

        # Dashboard summary now reflects saved run
        dash = client.get("/api/v1/dashboard/summary", headers=headers_a)
        assert dash.status_code == 200
        assert dash.json()["total_assessments"] == 1
        assert dash.json()["latest_assessment"]["assessment_id"] == assessment_id

    # Verify raw predicted_probability WAS persisted internally in database
    with app.state.db.session() as session:
        db_res = session.execute(
            select(AssessmentResult).where(AssessmentResult.assessment_id == uuid.UUID(assessment_id))
        ).scalar_one()
        assert 0.0 <= db_res.predicted_probability <= 1.0


@pytest.mark.parametrize(
    "bad_override",
    [
        {"BMI": 9},
        {"BMI": 101},
        {"GenHlth": 0},
        {"GenHlth": 6},
        {"Age": 0},
        {"Age": 14},
        {"Education": 7},
        {"Income": 9},
        {"MentHlth": 31},
        {"PhysHlth": -1},
        {"Smoker": 2},
        {"Smoker": True},
        {"BMI": 28.5},
        {"ExtraUnknown": 1},
    ],
)
def test_assessment_rejects_invalid_domain_values_with_422(
    tmp_path: Path,
    bad_override: dict[str, object],
) -> None:
    """Out-of-bounds values, booleans, floats, and unknown keys fail cleanly with 422."""
    app = _create_test_app(tmp_path)
    with TestClient(app) as client:
        headers = _register_user(client, email="val.check@example.edu")
        resp = client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"inputs": _valid_inputs(**bad_override)},
        )
        assert resp.status_code == 422


def test_assessment_enforces_cohort_gates_and_rate_limit(tmp_path: Path) -> None:
    """Ineligible cohorts get 403; unconfigured ML returns 503; excessive requests return 429."""
    # Unconfigured bundle -> 503 MODEL_ARTIFACT_UNAVAILABLE
    empty_bundle_app = _create_test_app(tmp_path / "no_ml")
    empty_bundle_app.state.ml_service = MLInferenceService(readiness_state="not_configured")
    with TestClient(empty_bundle_app) as client:
        headers = _register_user(client, email="unavail@example.edu")
        resp = client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"inputs": _valid_inputs()},
        )
        assert resp.status_code == 503
        assert resp.json()["error"]["code"] == "MODEL_ARTIFACT_UNAVAILABLE"

    if not REAL_MODEL_DIR.is_dir():
        return

    # Cohort gate checks & rate limiting
    app = _create_test_app(tmp_path / "gated", assessment_rate_limit=2)
    with TestClient(app) as client:
        minor_headers = _register_user(client, email="minor@example.edu", is_adult=False)
        unsure_headers = _register_user(client, email="unsure@example.edu", care_status="unsure")
        prediab_headers = _register_user(client, email="pre@example.edu", care_status="prediabetes")
        noconsent_headers = _register_user(client, email="noconsent@example.edu", include_ml_consent=False)

        assert (
            client.post(
                "/api/v1/assessments", headers=minor_headers, json={"inputs": _valid_inputs()}
            ).json()["error"]["code"]
            == "PEDIATRIC_ASSESSMENT_BLOCKED"
        )
        assert (
            client.post(
                "/api/v1/assessments", headers=unsure_headers, json={"inputs": _valid_inputs()}
            ).json()["error"]["code"]
            == "CARE_STATUS_CLARIFICATION_REQUIRED"
        )
        assert (
            client.post(
                "/api/v1/assessments", headers=prediab_headers, json={"inputs": _valid_inputs()}
            ).json()["error"]["code"]
            == "KNOWN_PREDIABETES_PATHWAY"
        )
        assert (
            client.post(
                "/api/v1/assessments", headers=noconsent_headers, json={"inputs": _valid_inputs()}
            ).json()["error"]["code"]
            == "MISSING_REQUIRED_CONSENT"
        )

        ok_headers = _register_user(client, email="ratelimit@example.edu")
        assert (
            client.post(
                "/api/v1/assessments", headers=ok_headers, json={"inputs": _valid_inputs()}
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/assessments", headers=ok_headers, json={"inputs": _valid_inputs()}
            ).status_code
            == 201
        )
        blocked = client.post("/api/v1/assessments", headers=ok_headers, json={"inputs": _valid_inputs()})
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMITED"
