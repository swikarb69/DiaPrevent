"""Unit and integrity tests for MLInferenceService, SHA-256 checks, tiering, and SHAP."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import AppError
from app.main import create_app
from app.services.ml_service import (
    EXPECTED_MODEL_JOBLIB_SHA256,
    EXPECTED_RUN_SUMMARY_SHA256,
    MLInferenceService,
    classify_operating_points,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_MODEL_DIR = REPO_ROOT / "artifacts" / "phase3" / "xgboost" / "primary" / "C"
REAL_BUNDLE_DIR = REPO_ROOT / "artifacts" / "bundle"


def _sample_inputs(**overrides: int) -> dict[str, int]:
    base = {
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
    base.update(overrides)
    return base


def test_operating_point_classification_boundaries() -> None:
    """Frozen thresholds 0.16 and 0.23 assign exact deterministic categorical bands."""
    assert classify_operating_points(0.159999, tau_screen=0.16, tau_f1=0.23) == (
        False,
        False,
        "below_research_operating_points",
    )
    assert classify_operating_points(0.16, tau_screen=0.16, tau_f1=0.23) == (
        True,
        False,
        "research_screening_band",
    )
    assert classify_operating_points(0.229999, tau_screen=0.16, tau_f1=0.23) == (
        True,
        False,
        "research_screening_band",
    )
    assert classify_operating_points(0.23, tau_screen=0.16, tau_f1=0.23) == (
        True,
        True,
        "research_balanced_band",
    )


def test_missing_or_corrupt_bundle_fails_closed_and_readiness_returns_503(tmp_path: Path) -> None:
    """Configured missing or tampered model artifacts fail closed with 503 readiness and inference."""
    missing_dir = tmp_path / "does_not_exist"
    app_missing = create_app(
        Settings(_env_file=None, APP_ENV="test", MODEL_BUNDLE_DIR=str(missing_dir))
    )
    with TestClient(app_missing) as client:
        assert client.get("/health/live").status_code == 200
        ready = client.get("/health/ready")
        assert ready.status_code == 503
        assert ready.json()["integrations"]["ml_inference"] == "unavailable"

    with pytest.raises(AppError) as exc_info:
        app_missing.state.ml_service.predict_and_explain(_sample_inputs())
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "MODEL_ARTIFACT_UNAVAILABLE"

    # Corrupt model.joblib / run_summary.json -> SHA-256 verification must block load
    tampered_dir = tmp_path / "tampered_bundle"
    tampered_dir.mkdir()
    (tampered_dir / "model.joblib").write_bytes(b"corrupt-model-bytes")
    (tampered_dir / "run_summary.json").write_text("{}", encoding="utf-8")

    tampered_svc = MLInferenceService.from_settings(
        Settings(_env_file=None, APP_ENV="test", MODEL_BUNDLE_DIR=str(tampered_dir))
    )
    assert tampered_svc.readiness_state == "unavailable"
    assert "SHA-256" in (tampered_svc.error_reason or "")


def test_real_xgboost_primary_c_bundle_verification_inference_and_shap(tmp_path: Path) -> None:
    """Verify frozen Phase 3 XGBoost Primary C model predictions and interventional SHAP if present."""
    if not REAL_MODEL_DIR.is_dir():
        pytest.skip("Real Phase 3 XGBoost Primary C directory absent in workspace.")

    bundle_source = REAL_BUNDLE_DIR if REAL_BUNDLE_DIR.is_dir() else REAL_MODEL_DIR
    svc = MLInferenceService.from_settings(
        Settings(_env_file=None, APP_ENV="test", MODEL_BUNDLE_DIR=str(bundle_source))
    )
    assert svc.readiness_state == "available"
    assert svc.tau_screen == 0.16
    assert svc.tau_f1 == 0.23

    outcome = svc.predict_and_explain(_sample_inputs(), include_local_shap=True)
    assert outcome.artifact_sha256 == EXPECTED_MODEL_JOBLIB_SHA256
    assert 0.0 <= outcome.predicted_probability <= 1.0
    assert outcome.config_id == "xgb_d5_lr0.05_unweighted"

    # Re-predict same vector deterministically
    outcome_repeat = svc.predict_and_explain(_sample_inputs(), include_local_shap=True)
    assert outcome.predicted_probability == pytest.approx(outcome_repeat.predicted_probability)

    # Low-risk vs higher-burden profile sanity
    low_outcome = svc.predict_and_explain(
        _sample_inputs(HighBP=0, HighChol=0, GenHlth=1, BMI=22, Age=2, PhysHlth=0, MentHlth=0)
    )
    high_outcome = svc.predict_and_explain(
        _sample_inputs(HighBP=1, HighChol=1, GenHlth=5, BMI=39, Age=10, DiffWalk=1, HeartDiseaseorAttack=1)
    )
    assert high_outcome.predicted_probability > low_outcome.predicted_probability

    if (bundle_source / "shap_background_100.npz").is_file():
        assert outcome.shap_explanation is not None
        assert outcome.shap_explanation.output_scale == "log_odds_raw"
        assert outcome.shap_explanation.base_value == pytest.approx(-2.694789, abs=1e-4)

    # Verify checksum enforcement catches 1-byte tamper of real run_summary.json
    tampered_copy = tmp_path / "copied_bundle"
    tampered_copy.mkdir()
    shutil.copy2(REAL_MODEL_DIR / "model.joblib", tampered_copy / "model.joblib")
    summary_obj = json.loads((REAL_MODEL_DIR / "run_summary.json").read_text(encoding="utf-8"))
    summary_obj["threshold_selection"]["tau_screen"]["threshold"] = 0.05
    (tampered_copy / "run_summary.json").write_text(json.dumps(summary_obj), encoding="utf-8")

    tampered_svc = MLInferenceService.from_settings(
        Settings(_env_file=None, APP_ENV="test", MODEL_BUNDLE_DIR=str(tampered_copy))
    )
    assert tampered_svc.readiness_state == "unavailable"
    assert EXPECTED_RUN_SUMMARY_SHA256 != "tampered"
