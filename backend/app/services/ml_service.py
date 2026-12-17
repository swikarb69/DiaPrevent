"""Fail-closed SHA-256-verified ML inference and local interventional SHAP service."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import pandas as pd
import shap
from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.schemas.assessments import (
    FEATURE_DOMAIN_GROUP,
    FEATURE_ORDER,
    ResultTierLiteral,
    ShapExplanationOut,
    ShapFactorOut,
)

logger = logging.getLogger("diaprevent.ml")

EXPECTED_MODEL_JOBLIB_SHA256 = "6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF"
EXPECTED_RUN_SUMMARY_SHA256 = "ABE4ABDA2EBCBC2F0C9554836BAE95AE50FB077A49A223E19F88DB2D62229565"
PROTOCOL_VERSION = "phase3_v1"
PRIMARY_MODEL_FAMILY = "xgboost"
PRIMARY_CONFIG_ID = "xgb_d5_lr0.05_unweighted"
PRIMARY_EXPERIMENT_ID = "C"

RESULT_TIER_LABELS: dict[ResultTierLiteral, str] = {
    "below_research_operating_points": "Below Research Screening Operating Point",
    "research_screening_band": "Meets Research Screening Operating Point",
    "research_balanced_band": "Meets Research Screening & Balanced Operating Points",
}


def compute_file_sha256(path: Path) -> str:
    """Compute uppercase hexadecimal SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _map_transformed_name_to_parent(transformed_name: str, expected_in: list[str]) -> str:
    stripped = transformed_name
    for prefix in ("binary__", "ordinal__", "numerical__", "remainder__"):
        if stripped.startswith(prefix):
            stripped = stripped[len(prefix) :]
            break
    if stripped in expected_in:
        return stripped
    for feat in expected_in:
        if stripped.startswith(f"{feat}_"):
            return feat
    raise ValueError(f"Cannot map transformed feature '{transformed_name}' to parent features.")


def _aggregate_shap_row(
    sv_row: np.ndarray,
    transformed_names: list[str],
    expected_in: list[str],
) -> dict[str, float]:
    aggregated: dict[str, float] = {feat: 0.0 for feat in expected_in}
    for idx, tname in enumerate(transformed_names):
        parent = _map_transformed_name_to_parent(str(tname), expected_in)
        aggregated[parent] += float(sv_row[idx])
    return aggregated


def classify_operating_points(
    probability: float,
    *,
    tau_screen: float,
    tau_f1: float,
) -> tuple[bool, bool, ResultTierLiteral]:
    """Map internal predicted probability to frozen Phase 3 categorical tier."""
    meets_screen = bool(probability >= tau_screen)
    meets_f1 = bool(probability >= tau_f1)
    if meets_f1:
        tier: ResultTierLiteral = "research_balanced_band"
    elif meets_screen:
        tier = "research_screening_band"
    else:
        tier = "below_research_operating_points"
    return meets_screen, meets_f1, tier


@dataclass(frozen=True)
class InferenceOutcome:
    """Complete internal ML evaluation output prior to persistence/redaction."""

    model_family: str
    config_id: str
    experiment_id: str
    protocol_version: str
    artifact_sha256: str
    predicted_probability: float
    tau_screen: float
    tau_f1: float
    meets_screening_operating_point: bool
    meets_f1_operating_point: bool
    result_tier: ResultTierLiteral
    shap_base_value: float | None
    shap_output_scale: str | None
    shap_contributions: dict[str, float] | None
    shap_explanation: ShapExplanationOut | None


class MLInferenceService:
    """Lifecycle-managed wrapper around verified Phase 3 XGBoost Primary C pipeline."""

    def __init__(
        self,
        *,
        readiness_state: Literal["not_configured", "available", "unavailable"],
        pipeline: Any = None,
        artifact_sha256: str | None = None,
        run_summary: dict[str, Any] | None = None,
        feature_names_in: list[str] | None = None,
        transformed_names: list[str] | None = None,
        tau_screen: float = 0.16,
        tau_f1: float = 0.23,
        shap_explainer: Any = None,
        shap_base_value: float | None = None,
        error_reason: str | None = None,
    ) -> None:
        self.readiness_state = readiness_state
        self._pipeline = pipeline
        self._artifact_sha256 = artifact_sha256
        self._run_summary = run_summary or {}
        self._feature_names_in = feature_names_in or list(FEATURE_ORDER)
        self._transformed_names = transformed_names or []
        self.tau_screen = tau_screen
        self.tau_f1 = tau_f1
        self._shap_explainer = shap_explainer
        self._shap_base_value = shap_base_value
        self.error_reason = error_reason

    @classmethod
    def from_settings(cls, settings: Settings) -> MLInferenceService:
        """Load and verify the frozen Phase 3 bundle at startup; fail closed on any defect."""
        if not settings.MODEL_BUNDLE_DIR:
            return cls(
                readiness_state="not_configured",
                error_reason="MODEL_BUNDLE_DIR is not configured.",
            )

        bundle_dir = Path(settings.MODEL_BUNDLE_DIR).expanduser()
        model_path = bundle_dir / "model.joblib"
        summary_path = bundle_dir / "run_summary.json"
        bg_path = bundle_dir / "shap_background_100.npz"
        manifest_path = bundle_dir / "bundle_manifest.json"

        try:
            if not bundle_dir.is_dir():
                raise FileNotFoundError("Configured MODEL_BUNDLE_DIR does not exist.")
            if not model_path.is_file() or not summary_path.is_file():
                raise FileNotFoundError("Required model.joblib or run_summary.json is missing.")

            model_sha = compute_file_sha256(model_path)
            summary_sha = compute_file_sha256(summary_path)

            if settings.REQUIRE_MODEL_SHA256_VERIFICATION:
                if model_sha != EXPECTED_MODEL_JOBLIB_SHA256:
                    raise ValueError("model.joblib SHA-256 verification failed.")
                if summary_sha != EXPECTED_RUN_SUMMARY_SHA256:
                    raise ValueError("run_summary.json SHA-256 verification failed.")

            summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
            if summary_data.get("experiment_id") != PRIMARY_EXPERIMENT_ID:
                raise ValueError("run_summary.json experiment_id mismatch.")
            if summary_data.get("model_family") != PRIMARY_MODEL_FAMILY:
                raise ValueError("run_summary.json model_family mismatch.")
            selected_cfg = summary_data.get("selected_configuration", {})
            if selected_cfg.get("config_id") != PRIMARY_CONFIG_ID:
                raise ValueError("run_summary.json selected config_id mismatch.")

            thresholds = summary_data.get("threshold_selection", {})
            tau_screen = float(thresholds["tau_screen"]["threshold"])
            tau_f1 = float(thresholds["tau_f1"]["threshold"])

            pipeline = joblib.load(model_path)
            prep = pipeline.named_steps.get("preprocessor")
            xgb_model = pipeline.named_steps.get("model")
            if prep is None or xgb_model is None:
                raise ValueError("Loaded pipeline missing expected 'preprocessor' or 'model' steps.")

            feature_names_in = [str(col) for col in prep.feature_names_in_]
            if tuple(feature_names_in) != FEATURE_ORDER:
                raise ValueError("Loaded preprocessor feature order does not match approved 21 features.")
            transformed_names = [str(col) for col in prep.get_feature_names_out()]

            shap_explainer = None
            shap_base_value = None
            if bg_path.is_file():
                if manifest_path.is_file():
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    expected_bg_sha = (
                        manifest.get("files", {})
                        .get("shap_background_100.npz", {})
                        .get("sha256", "")
                    )
                    if expected_bg_sha and compute_file_sha256(bg_path) != str(expected_bg_sha).upper():
                        raise ValueError("shap_background_100.npz SHA-256 verification failed.")
                with np.load(bg_path, allow_pickle=True) as npz:
                    xt_bg = np.asarray(npz["xt_bg"], dtype=np.float64)
                shap_explainer = shap.TreeExplainer(
                    xgb_model,
                    data=xt_bg,
                    feature_perturbation="interventional",
                    model_output="raw",
                )
                shap_base_value = float(np.asarray(shap_explainer.expected_value).reshape(-1)[0])

            logger.info(
                "Verified research ML bundle initialized",
                extra={
                    "model_family": PRIMARY_MODEL_FAMILY,
                    "config_id": PRIMARY_CONFIG_ID,
                    "artifact_sha256": model_sha,
                    "shap_enabled": shap_explainer is not None,
                },
            )
            return cls(
                readiness_state="available",
                pipeline=pipeline,
                artifact_sha256=model_sha,
                run_summary=summary_data,
                feature_names_in=feature_names_in,
                transformed_names=transformed_names,
                tau_screen=tau_screen,
                tau_f1=tau_f1,
                shap_explainer=shap_explainer,
                shap_base_value=shap_base_value,
            )
        except Exception as exc:
            logger.error(
                "ML model bundle initialization failed; failing closed",
                extra={"reason": str(exc)},
            )
            return cls(
                readiness_state="unavailable",
                error_reason=str(exc),
            )

    def predict_and_explain(
        self,
        ordered_inputs: dict[str, int],
        *,
        include_local_shap: bool = True,
    ) -> InferenceOutcome:
        """Execute deterministic inference and optional single-row interventional SHAP."""
        if self.readiness_state != "available" or self._pipeline is None or self._artifact_sha256 is None:
            raise AppError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="MODEL_ARTIFACT_UNAVAILABLE",
                message="Research ML model bundle is unavailable or failed integrity verification.",
            )

        row_frame = pd.DataFrame(
            [{feat: int(ordered_inputs[feat]) for feat in self._feature_names_in}],
            columns=self._feature_names_in,
        )
        probs = np.asarray(self._pipeline.predict_proba(row_frame)[:, 1], dtype=np.float64)
        prob = float(probs[0])
        if not np.isfinite(prob) or prob < 0.0 or prob > 1.0:
            raise AppError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="MODEL_ARTIFACT_UNAVAILABLE",
                message="ML inference returned an invalid probability score.",
            )

        meets_screen, meets_f1, tier = classify_operating_points(
            prob,
            tau_screen=self.tau_screen,
            tau_f1=self.tau_f1,
        )

        shap_base: float | None = None
        shap_scale: str | None = None
        shap_dict: dict[str, float] | None = None
        shap_out: ShapExplanationOut | None = None

        if include_local_shap and self._shap_explainer is not None and self._shap_base_value is not None:
            try:
                prep = self._pipeline.named_steps["preprocessor"]
                xgb_model = self._pipeline.named_steps["model"]
                xt_row = np.asarray(prep.transform(row_frame[self._feature_names_in]), dtype=np.float64)
                sv_raw = np.asarray(self._shap_explainer.shap_values(xt_row), dtype=np.float64)
                sv_1d = sv_raw[0] if sv_raw.ndim == 2 else sv_raw.reshape(-1)
                margin = float(np.asarray(xgb_model.predict(xt_row, output_margin=True), dtype=np.float64)[0])
                additivity_err = abs(self._shap_base_value + float(np.sum(sv_1d)) - margin)
                if additivity_err >= 1e-4:
                    raise ValueError(f"SHAP additivity check failed ({additivity_err:.2e}).")

                aggregated = _aggregate_shap_row(sv_1d, self._transformed_names, self._feature_names_in)
                shap_base = round(self._shap_base_value, 6)
                shap_scale = "log_odds_raw"
                shap_dict = {k: round(v, 6) for k, v in aggregated.items()}

                pos_factors = sorted(
                    [(k, v) for k, v in aggregated.items() if v > 0],
                    key=lambda item: (-item[1], item[0]),
                )[:5]
                neg_factors = sorted(
                    [(k, v) for k, v in aggregated.items() if v < 0],
                    key=lambda item: (item[1], item[0]),
                )[:5]
                shap_out = ShapExplanationOut(
                    output_scale="log_odds_raw",
                    base_value=shap_base,
                    top_positive_factors=[
                        ShapFactorOut(
                            feature=feat,
                            domain_group=FEATURE_DOMAIN_GROUP[feat],
                            shap_value=round(val, 6),
                        )
                        for feat, val in pos_factors
                    ],
                    top_negative_factors=[
                        ShapFactorOut(
                            feature=feat,
                            domain_group=FEATURE_DOMAIN_GROUP[feat],
                            shap_value=round(val, 6),
                        )
                        for feat, val in neg_factors
                    ],
                    caveat=(
                        "SHAP values explain statistical weights inside the Phase 3 XGBoost "
                        "survey model on the log-odds scale—not medical causation."
                    ),
                )
            except Exception as exc:
                logger.warning(
                    "Local SHAP computation failed; returning categorical result without SHAP",
                    extra={"reason": str(exc)},
                )

        return InferenceOutcome(
            model_family=PRIMARY_MODEL_FAMILY,
            config_id=PRIMARY_CONFIG_ID,
            experiment_id=PRIMARY_EXPERIMENT_ID,
            protocol_version=PROTOCOL_VERSION,
            artifact_sha256=self._artifact_sha256,
            predicted_probability=prob,
            tau_screen=self.tau_screen,
            tau_f1=self.tau_f1,
            meets_screening_operating_point=meets_screen,
            meets_f1_operating_point=meets_f1,
            result_tier=tier,
            shap_base_value=shap_base,
            shap_output_scale=shap_scale,
            shap_contributions=shap_dict,
            shap_explanation=shap_out,
        )
