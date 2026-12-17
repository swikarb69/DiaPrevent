"""Automated integrity checks for reports/phase3_final_experimental_report.md and README.md."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FINAL_REPORT_PATH = REPO_ROOT / "reports" / "phase3_final_experimental_report.md"
README_PATH = REPO_ROOT / "README.md"
ARTIFACTS_DIR = REPO_ROOT / "artifacts" / "phase3"


def test_final_report_required_sections_and_no_placeholders() -> None:
    text = FINAL_REPORT_PATH.read_text(encoding="utf-8")
    for sec_num in range(1, 20):
        assert f"## {sec_num}." in text, f"Missing required Section {sec_num}"

    # Groundedness / zero-placeholder / non-zero-p-value safeguards
    assert "TODO" not in text
    assert "TBD" not in text
    assert "| `0.0` |" not in text, "Underflowed McNemar p-value must not be reported as literal 0.0."
    assert "does not validate a pediatric" in text.lower() or "cannot validate a pediatric model" in text.lower()
    assert "do not predict future diabetes onset" in text.lower() or "do **not** predict future diabetes incidence" in text.lower()
    assert "no causal" in text.lower()


def test_final_report_relative_links_and_figures_resolve() -> None:
    text = FINAL_REPORT_PATH.read_text(encoding="utf-8")
    # Match Markdown links & image targets: [label](target)
    targets = re.findall(r"\[[^\]]+\]\(([^)]+)\)", text)
    assert len(targets) > 0

    for target in targets:
        if target.startswith("http://") or target.startswith("https://") or target.startswith("#"):
            continue
        clean_target = target.split("#")[0]
        resolved = (FINAL_REPORT_PATH.parent / clean_target).resolve()
        if "artifacts/phase3" in clean_target and not ARTIFACTS_DIR.exists():
            continue
        assert resolved.exists(), f"Broken local link/figure reference in final report: {target} -> {resolved}"

    # Verify README local links too
    readme_text = README_PATH.read_text(encoding="utf-8")
    for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", readme_text):
        if target.startswith("http://") or target.startswith("https://") or target.startswith("#"):
            continue
        resolved = (README_PATH.parent / target.split("#")[0]).resolve()
        assert resolved.exists(), f"Broken link in README.md: {target} -> {resolved}"


def test_final_report_numerical_alignment_with_saved_artifacts() -> None:
    if not ARTIFACTS_DIR.exists():
        pytest.skip("Generated artifacts/phase3 directory not present.")

    text = FINAL_REPORT_PATH.read_text(encoding="utf-8")

    # 1. Verify ALL 30 primary test rows match CSV (PR-AUC, ROC-AUC, Brier)
    prim_ci = pd.read_csv(ARTIFACTS_DIR / "model_comparison" / "primary_metrics_with_ci.csv")
    assert len(prim_ci) == 30
    for _, row in prim_ci.iterrows():
        assert f"{row['test_pr_auc']:.4f}" in text, f"Missing test_pr_auc for {row['experiment_id']}/{row['model_family']}"
        assert f"{row['test_roc_auc']:.4f}" in text, f"Missing test_roc_auc for {row['experiment_id']}/{row['model_family']}"
        assert f"{row['test_brier']:.4f}" in text, f"Missing test_brier for {row['experiment_id']}/{row['model_family']}"

    # 2. Verify ALL 24 confirmatory paired bootstrap contrasts match CSV
    boot_m24 = pd.read_csv(ARTIFACTS_DIR / "model_comparison" / "primary_confirmatory_bootstrap_m24.csv")
    assert len(boot_m24) == 24
    for _, row in boot_m24.iterrows():
        sign = "+" if row["delta_pr_auc"] >= 0 else ""
        assert f"{sign}{row['delta_pr_auc']:.4f}" in text, f"Missing delta_pr_auc for {row['contrast_id']}"
        assert f"{row['pr_p_holm']:.4f}" in text, f"Missing pr_p_holm for {row['contrast_id']}"

    # 3. Verify calibration C & C-S2 exact values match calibration_summary.csv
    cal_df = pd.read_csv(ARTIFACTS_DIR / "calibration" / "calibration_summary.csv")
    xgb_cs2_cal = cal_df[
        (cal_df["split_mode"] == "primary")
        & (cal_df["experiment_id"] == "C-S2")
        & (cal_df["model_family"] == "xgboost")
    ].iloc[0]
    assert f"{xgb_cs2_cal['brier_score']:.6f}" in text or f"{xgb_cs2_cal['brier_score']:.4f}" in text
    assert f"{xgb_cs2_cal['mean_predicted_prob']:.4f}" in text
    assert f"{xgb_cs2_cal['calibration_intercept_at_slope1']:.4f}" in text

    # 4. Verify SHAP feature group shares match CSV
    grp_df = pd.read_csv(ARTIFACTS_DIR / "explainability" / "feature_group_shap_summary.csv")
    xgb_c_l = grp_df[
        (grp_df["model_family"] == "xgboost")
        & (grp_df["experiment_id"] == "C")
        & (grp_df["domain_group"] == "L")
    ].iloc[0]
    assert f"{xgb_c_l['group_share_pct']:.2f}%" in text

    # 5. Verify raw, Phase 2, and Phase 3 manifest SHA-256 hashes match on-disk files
    import hashlib

    hash_targets = [
        REPO_ROOT / "data" / "raw" / "diabetes_health_indicators.csv",
        REPO_ROOT / "data" / "processed" / "manifests" / "primary_split_manifest.csv",
        REPO_ROOT / "data" / "processed" / "manifests" / "dedup_split_manifest.csv",
        REPO_ROOT / "data" / "processed" / "manifests" / "sensitivity_splits.csv",
        ARTIFACTS_DIR / "logistic_regression" / "summary" / "run_manifest.json",
        ARTIFACTS_DIR / "random_forest" / "summary" / "run_manifest.json",
        ARTIFACTS_DIR / "xgboost" / "summary" / "run_manifest.json",
        ARTIFACTS_DIR / "model_comparison" / "comparison_manifest.json",
        ARTIFACTS_DIR / "calibration" / "calibration_manifest.json",
        ARTIFACTS_DIR / "explainability" / "explainability_manifest.json",
    ]
    for path in hash_targets:
        if path.exists():
            digest = hashlib.sha256(path.read_bytes()).hexdigest().upper()
            assert digest in text, f"Missing expected SHA-256 {digest} for {path}"
