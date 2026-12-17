"""Automated unit and integration tests for Phase 3 Step 6 (Calibration)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import brier_score_loss, log_loss

from src.data.feature_groups import DEDUP_ROW_ID_COL, RANDOM_SEED, ROW_ID_COL, SOURCE_ROW_ID_COL
from src.evaluation.calibration import (
    DEFAULT_CALIBRATION_OUTPUT_DIR,
    compute_binned_calibration_table,
    compute_calibration_intercept_and_slope,
    evaluate_probability_calibration,
    run_calibration_analysis,
)
from src.evaluation.model_comparison import DEDUP_EXPERIMENTS, MODEL_FAMILIES, PRIMARY_EXPERIMENTS


def test_brier_log_loss_and_calibration_slope_intercept() -> None:
    rng = np.random.default_rng(RANDOM_SEED)
    n = 4000
    logits = rng.normal(-1.8, 1.1, size=n)
    probs = 1.0 / (1.0 + np.exp(-logits))
    y_true = (rng.random(n) < probs).astype(np.int64)

    metrics, bins_df = evaluate_probability_calibration(y_true, probs, n_bins=10)
    assert metrics["brier_score"] == pytest.approx(brier_score_loss(y_true, probs), abs=1e-12)
    assert metrics["log_loss"] == pytest.approx(log_loss(y_true, probs, labels=[0, 1]), abs=1e-12)
    # Well-calibrated synthetic logits should have slope near 1.0 and intercept near 0.0
    assert abs(metrics["calibration_slope"] - 1.0) < 0.08
    assert abs(metrics["calibration_intercept_at_slope1"]) < 0.08
    assert abs(metrics["calibration_in_the_large_diff"]) < 0.02

    # Verify positive log-odds shift +ln(6) induces calibration_intercept_at_slope1 ~ -ln(6)
    shift = np.log(6.0)
    shifted_probs = 1.0 / (1.0 + np.exp(-(logits + shift)))
    shifted_cal = compute_calibration_intercept_and_slope(y_true, shifted_probs)
    assert abs(shifted_cal["calibration_slope"] - 1.0) < 0.08
    assert abs(shifted_cal["calibration_intercept_at_slope1"] + shift) < 0.08

    # Both uniform and quantile bins must sum exactly to N
    assert int(bins_df.loc[bins_df["strategy"] == "uniform", "count"].sum()) == n
    assert int(bins_df.loc[bins_df["strategy"] == "quantile", "count"].sum()) == n


def test_binned_calibration_ece_exact_hand_calculation() -> None:
    # 4 rows: bin [0.0, 0.5) has 2 rows (probs 0.1, 0.3 -> mean 0.2; y 0, 0 -> obs 0.0 -> gap 0.2)
    # bin [0.5, 1.0] has 2 rows (probs 0.7, 0.9 -> mean 0.8; y 1, 1 -> obs 1.0 -> gap 0.2)
    y_true = np.array([0, 0, 1, 1], dtype=np.int64)
    y_prob = np.array([0.1, 0.3, 0.7, 0.9], dtype=np.float64)
    df_u, sum_u = compute_binned_calibration_table(y_true, y_prob, n_bins=2, strategy="uniform")
    assert len(df_u) == 2
    assert sum_u["ece_uniform_2"] == pytest.approx(0.2, abs=1e-12)
    assert sum_u["mce_uniform_2"] == pytest.approx(0.2, abs=1e-12)
    assert sum_u["non_empty_bins_uniform_2"] == 2


def test_calibration_invalid_inputs_and_alignment_rejection(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="NaN or infinite"):
        evaluate_probability_calibration(np.array([0, 1]), np.array([0.2, np.nan]))
    with pytest.raises(ValueError, match="within \\[0.0, 1.0\\]"):
        evaluate_probability_calibration(np.array([0, 1]), np.array([0.2, 1.2]))
    with pytest.raises(ValueError, match="Both classes"):
        compute_calibration_intercept_and_slope(np.array([0, 0, 0]), np.array([0.1, 0.2, 0.3]))

    # Minimal synthetic Phase 3 directory -> perturb row_id in one file and assert detection
    art_dir = tmp_path / "phase3"
    rng = np.random.default_rng(7)
    y = np.array([0] * 30 + [1] * 10, dtype=np.int64)
    ids = np.arange(40, dtype=np.int64)
    yp = np.clip(0.1 + 0.5 * y + rng.normal(0, 0.05, size=40), 0.01, 0.99)
    brier_val = float(brier_score_loss(y, yp))

    for fam in MODEL_FAMILIES:
        (art_dir / fam / "summary").mkdir(parents=True)
        (art_dir / fam / "summary" / "run_manifest.json").write_text("{}", encoding="utf-8")
        for mode, exps in [("primary", PRIMARY_EXPERIMENTS), ("dedup", DEDUP_EXPERIMENTS)]:
            for exp_id in exps:
                d = art_dir / fam / mode / exp_id
                d.mkdir(parents=True)
                cfg = (
                    {"config_id": "xgb_c", "scale_pos_weight_mode": "unit", "scale_pos_weight": 1.0}
                    if fam == "xgboost"
                    else {"config_id": f"{fam}_c", "class_weight": None}
                )
                (d / "run_summary.json").write_text(
                    json.dumps({"selected_configuration": cfg, "test_metrics": {"brier_score": brier_val}}),
                    encoding="utf-8",
                )
                if mode == "primary" and exp_id == "C-S2" and fam == "xgboost":
                    # Minimal validation_configs.json for C-S2 investigation
                    (d / "validation_configs.json").write_text(
                        json.dumps([
                            {"config_id": "xgb_d3_lr0.05_unweighted", "config": {"scale_pos_weight_mode": "unit", "scale_pos_weight": 1.0}, "val_ranking": {"pr_auc": 0.40, "roc_auc": 0.80, "brier_score": 0.10}},
                            {"config_id": "xgb_d3_lr0.1_balanced", "config": {"scale_pos_weight_mode": "train_ratio", "scale_pos_weight": 3.0}, "val_ranking": {"pr_auc": 0.41, "roc_auc": 0.81, "brier_score": 0.18}},
                        ]),
                        encoding="utf-8",
                    )
                df = pd.DataFrame({
                    (DEDUP_ROW_ID_COL if mode == "dedup" else ROW_ID_COL): ids,
                    **({SOURCE_ROW_ID_COL: ids} if mode == "dedup" else {}),
                    "y_true": y,
                    "y_prob": yp,
                })
                df.to_csv(d / "test_predictions.csv", index=False)

    # Works cleanly first
    out_ok = tmp_path / "cal_ok"
    m_ok = run_calibration_analysis(artifacts_dir=art_dir, output_dir=out_ok, generate_plots=False)
    assert m_ok["runs_evaluated"] == 39
    assert m_ok["post_hoc_calibration_applied"] is False

    # Now flip row_ids in one primary file -> must fail alignment assertion
    bad_path = art_dir / "xgboost" / "primary" / "C" / "test_predictions.csv"
    bad_df = pd.read_csv(bad_path)
    bad_df[ROW_ID_COL] = bad_df[ROW_ID_COL].to_numpy()[::-1]
    bad_df.to_csv(bad_path, index=False)
    with pytest.raises(AssertionError, match="Alignment error"):
        run_calibration_analysis(artifacts_dir=art_dir, output_dir=tmp_path / "cal_bad", generate_plots=False)


def test_real_calibration_artifacts_if_generated() -> None:
    manifest_path = DEFAULT_CALIBRATION_OUTPUT_DIR / "calibration_manifest.json"
    if not manifest_path.exists():
        pytest.skip("Calibration artifacts not generated yet.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["runs_evaluated"] == 39
    assert manifest["post_hoc_calibration_applied"] is False
    assert len(manifest["generated_figures"]) == 4
    for p_str in manifest["generated_figures"].values():
        assert Path(p_str).exists()

    cal_df = pd.read_csv(DEFAULT_CALIBRATION_OUTPUT_DIR / "calibration_summary.csv")
    assert len(cal_df) == 39
    cs2 = json.loads((DEFAULT_CALIBRATION_OUTPUT_DIR / "cs2_anomaly_investigation.json").read_text(encoding="utf-8"))
    assert cs2["alignment_verified"] is True
    assert cs2["selected_config_id"] == "xgb_d3_lr0.1_balanced"
