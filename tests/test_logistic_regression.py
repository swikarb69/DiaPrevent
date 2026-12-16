"""Automated unit and integration tests for Phase 3 Step 2 (Logistic Regression)."""

from __future__ import annotations

import json
import platform
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
import sklearn

from src.data.duplicates import build_deduplicated_xy_dataset
from src.data.feature_groups import (
    ALL_FEATURES,
    DEDUP_ROW_ID_COL,
    EXPERIMENTS,
    IDENTIFIER_COLS,
    RANDOM_SEED,
    ROW_ID_COL,
    SOURCE_ROW_ID_COL,
    TARGET_COL,
    get_experiment_features,
)
from src.data.splitting import assign_group_stratified_split
from src.data.validation import attach_row_ids
from src.evaluation.metrics import (
    compute_classification_metrics,
    compute_ranking_and_calibration_metrics,
)
from src.evaluation.thresholds import (
    select_f1_threshold,
    select_screening_threshold,
    select_validation_thresholds,
)
from src.models.logistic_regression import (
    APPROVED_LR_CONFIGS,
    DEFAULT_ARTIFACTS_DIR,
    DEDUP_EXPERIMENTS,
    OWN_SIG_SENSITIVITY_EXPERIMENTS,
    PRIMARY_EXPERIMENTS,
    build_lr_pipeline,
    get_runtime_environment_metadata,
    run_all_lr_experiments,
    run_single_lr_experiment,
    select_best_validation_config,
)


def _make_synthetic_processed_dir(tmp_path: Path) -> Path:
    """Create a synthetic Phase-2-structured processed directory in tmp_path."""
    rng = np.random.default_rng(RANDOM_SEED)
    n_rows = 240
    data: dict[str, np.ndarray] = {
        "HighBP": rng.integers(0, 2, size=n_rows),
        "HighChol": rng.integers(0, 2, size=n_rows),
        "CholCheck": rng.integers(0, 2, size=n_rows),
        "BMI": rng.integers(18, 45, size=n_rows),
        "Smoker": rng.integers(0, 2, size=n_rows),
        "Stroke": rng.integers(0, 2, size=n_rows),
        "HeartDiseaseorAttack": rng.integers(0, 2, size=n_rows),
        "PhysActivity": rng.integers(0, 2, size=n_rows),
        "Fruits": rng.integers(0, 2, size=n_rows),
        "Veggies": rng.integers(0, 2, size=n_rows),
        "HvyAlcoholConsump": rng.integers(0, 2, size=n_rows),
        "AnyHealthcare": rng.integers(0, 2, size=n_rows),
        "NoDocbcCost": rng.integers(0, 2, size=n_rows),
        "GenHlth": rng.integers(1, 6, size=n_rows),
        "MentHlth": rng.integers(0, 31, size=n_rows),
        "PhysHlth": rng.integers(0, 31, size=n_rows),
        "DiffWalk": rng.integers(0, 2, size=n_rows),
        "Sex": rng.integers(0, 2, size=n_rows),
        "Age": rng.integers(1, 14, size=n_rows),
        "Education": rng.integers(1, 7, size=n_rows),
        "Income": rng.integers(1, 9, size=n_rows),
    }
    df = pd.DataFrame(data)
    # Create an informative binary target correlated with HighBP, BMI, GenHlth
    logits = -2.5 + 1.1 * df["HighBP"] + 0.06 * (df["BMI"] - 25) + 0.4 * (df["GenHlth"] - 2)
    probs = 1.0 / (1.0 + np.exp(-logits))
    df[TARGET_COL] = (rng.random(n_rows) < probs).astype(np.int64)
    # Guarantee at least a few exact (X, y) duplicates so dedup differs from primary
    df = pd.concat([df, df.iloc[:15].copy()], ignore_index=True)

    raw_with_ids = attach_row_ids(df, id_col=ROW_ID_COL)
    dedup_df = build_deduplicated_xy_dataset(raw_with_ids, feature_cols=ALL_FEATURES, target_col=TARGET_COL)

    sp_prim, _ = assign_group_stratified_split(df, ALL_FEATURES, seed=RANDOM_SEED)
    sp_dedup, _ = assign_group_stratified_split(dedup_df, ALL_FEATURES, seed=RANDOM_SEED)

    proc_dir = tmp_path / "processed"
    (proc_dir / "primary").mkdir(parents=True)
    (proc_dir / "dedup").mkdir(parents=True)
    (proc_dir / "manifests").mkdir(parents=True)

    for part in ("train", "val", "test"):
        raw_with_ids.loc[sp_prim == part].to_csv(proc_dir / "primary" / f"{part}.csv", index=False)
        dedup_df.loc[sp_dedup == part].to_csv(proc_dir / "dedup" / f"{part}.csv", index=False)

    sens_dict: dict[str, object] = {
        ROW_ID_COL: raw_with_ids[ROW_ID_COL].to_numpy(),
        TARGET_COL: raw_with_ids[TARGET_COL].to_numpy(),
    }
    for exp_id in OWN_SIG_SENSITIVITY_EXPERIMENTS:
        spec = EXPERIMENTS[exp_id]
        assert spec.manifest_column is not None
        sp_s, _ = assign_group_stratified_split(df, spec.features, seed=RANDOM_SEED)
        sens_dict[spec.manifest_column] = sp_s.to_numpy()
    pd.DataFrame(sens_dict).to_csv(proc_dir / "manifests" / "sensitivity_splits.csv", index=False)
    return proc_dir


# ---------------------------------------------------------------------------
# 1. Exact eight approved configurations & experiment sets
# ---------------------------------------------------------------------------
def test_exact_eight_approved_lr_configs() -> None:
    assert len(APPROVED_LR_CONFIGS) == 8
    observed_pairs = [(cfg.C, cfg.class_weight) for cfg in APPROVED_LR_CONFIGS]
    expected_pairs = [
        (0.01, None),
        (0.01, "balanced"),
        (0.1, None),
        (0.1, "balanced"),
        (1.0, None),
        (1.0, "balanced"),
        (10.0, None),
        (10.0, "balanced"),
    ]
    assert observed_pairs == expected_pairs
    for cfg in APPROVED_LR_CONFIGS:
        assert cfg.solver == "lbfgs"
        assert cfg.max_iter == 1000
        assert cfg.random_state == RANDOM_SEED

    assert len(PRIMARY_EXPERIMENTS) == 10
    assert len(OWN_SIG_SENSITIVITY_EXPERIMENTS) == 6
    assert len(DEDUP_EXPERIMENTS) == 3


# ---------------------------------------------------------------------------
# 2. Metrics, confusion matrix, specificity & undefined metric handling
# ---------------------------------------------------------------------------
def test_classification_metrics_positive_class_and_specificity() -> None:
    # 5 positives (class 1), 5 negatives (class 0)
    y_true = np.array([1, 1, 1, 1, 1, 0, 0, 0, 0, 0])
    y_prob = np.array([0.9, 0.8, 0.6, 0.4, 0.2, 0.7, 0.3, 0.2, 0.1, 0.05])
    # At threshold 0.5: TP=3 (0.9,0.8,0.6), FN=2 (0.4,0.2), FP=1 (0.7), TN=4
    m = compute_classification_metrics(y_true, y_prob, threshold=0.5)
    assert m["confusion_matrix"] == [[4, 1], [2, 3]]
    assert m["tp"] == 3 and m["fp"] == 1 and m["fn"] == 2 and m["tn"] == 4
    assert pytest.approx(m["precision"]) == 3 / 4
    assert pytest.approx(m["recall"]) == 3 / 5
    assert pytest.approx(m["specificity"]) == 4 / 5
    assert pytest.approx(m["f1"]) == (2 * 3) / (2 * 3 + 1 + 2)
    assert pytest.approx(m["balanced_accuracy"]) == 0.5 * (3 / 5 + 4 / 5)
    assert m["undefined_metrics"] == []


def test_undefined_metrics_are_explicit_none() -> None:
    # Predict all negative -> TP=0, FP=0 -> precision undefined (None), not 0.0!
    y_true = np.array([1, 1, 0, 0])
    y_prob = np.array([0.2, 0.1, 0.3, 0.05])
    m = compute_classification_metrics(y_true, y_prob, threshold=0.5)
    assert m["precision"] is None
    assert "precision" in m["undefined_metrics"]
    assert m["recall"] == 0.0
    assert m["specificity"] == 1.0

    # Single-class ranking metrics -> PR-AUC & ROC-AUC explicitly None
    r = compute_ranking_and_calibration_metrics(np.array([0, 0, 0, 0]), np.array([0.1, 0.2, 0.3, 0.4]))
    assert r["pr_auc"] is None
    assert r["roc_auc"] is None
    assert set(r["undefined_metrics"]) == {"pr_auc", "roc_auc"}


# ---------------------------------------------------------------------------
# 3. Threshold selection, deterministic tie-breaking & fallback
# ---------------------------------------------------------------------------
def test_f1_threshold_tie_breaking() -> None:
    # Exact identical confusion matrix across thresholds 0.40..0.60
    # -> equal F1 and equal Recall, so tie-breaker 3 must select largest tau = 0.60
    y_true = np.array([1, 1, 0, 0])
    y_prob = np.array([0.85, 0.65, 0.35, 0.10])
    grid = (0.40, 0.50, 0.60, 0.70)
    res = select_f1_threshold(y_true, y_prob, threshold_grid=grid)
    assert res["threshold"] == 0.60
    assert res["metrics"]["f1"] == 1.0


def test_screening_threshold_feasibility_and_infeasible_fallback() -> None:
    y_true = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    y_prob = np.array([0.90, 0.70, 0.50, 0.30, 0.40, 0.20, 0.10, 0.05])

    # At tau=0.30: TP=4 (recall=1.0), FP=1 (spec=0.75); at tau=0.50: TP=3 (recall=0.75), FP=0 (spec=1.0)
    res_feasible = select_screening_threshold(
        y_true, y_prob, min_recall=0.75, threshold_grid=(0.30, 0.50, 0.70)
    )
    assert res_feasible["feasible_recall_target"] is True
    assert res_feasible["fallback_applied"] is False
    assert res_feasible["threshold"] == 0.50
    assert res_feasible["metrics"]["specificity"] == 1.0

    # Infeasible case: even lowest grid cutoff gives recall=0.50 < 0.90
    res_infeasible = select_screening_threshold(
        y_true, y_prob, min_recall=0.90, threshold_grid=(0.60, 0.80)
    )
    assert res_infeasible["feasible_recall_target"] is False
    assert res_infeasible["fallback_applied"] is True
    assert res_infeasible["threshold"] == 0.60


# ---------------------------------------------------------------------------
# 4. Configuration selection & pipeline training-only fitting
# ---------------------------------------------------------------------------
def test_deterministic_config_selection_tie_breakers() -> None:
    # Tie on PR-AUC and ROC-AUC; prefer lower Brier, then smaller C, then unweighted
    candidates = [
        {
            "config_id": "lr_c1.0_balanced",
            "config": {"config_id": "lr_c1.0_balanced", "C": 1.0, "class_weight": "balanced"},
            "val_ranking": {"pr_auc": 0.40, "roc_auc": 0.80, "brier_score": 0.15},
        },
        {
            "config_id": "lr_c0.1_unweighted",
            "config": {"config_id": "lr_c0.1_unweighted", "C": 0.1, "class_weight": None},
            "val_ranking": {"pr_auc": 0.40, "roc_auc": 0.80, "brier_score": 0.12},
        },
        {
            "config_id": "lr_c1.0_unweighted",
            "config": {"config_id": "lr_c1.0_unweighted", "C": 1.0, "class_weight": None},
            "val_ranking": {"pr_auc": 0.40, "roc_auc": 0.80, "brier_score": 0.12},
        },
    ]
    winner = select_best_validation_config(candidates)
    assert winner["config_id"] == "lr_c0.1_unweighted"

    # Full tie on PR-AUC, ROC-AUC, Brier, C, and class_weight -> lexicographically largest config_id
    full_tie = [
        {
            "config_id": "lr_alpha",
            "config": {"config_id": "lr_alpha", "C": 0.1, "class_weight": None},
            "val_ranking": {"pr_auc": 0.40, "roc_auc": 0.80, "brier_score": 0.12},
        },
        {
            "config_id": "lr_zeta",
            "config": {"config_id": "lr_zeta", "C": 0.1, "class_weight": None},
            "val_ranking": {"pr_auc": 0.40, "roc_auc": 0.80, "brier_score": 0.12},
        },
    ]
    assert select_best_validation_config(full_tie)["config_id"] == "lr_zeta"


def test_pipeline_fits_only_on_train_and_transforms_val_test_without_refit(tmp_path: Path) -> None:
    proc_dir = _make_synthetic_processed_dir(tmp_path)
    train_df = pd.read_csv(proc_dir / "primary" / "train.csv")
    val_df = pd.read_csv(proc_dir / "primary" / "val.csv")
    feats = get_experiment_features("C")

    pipe = build_lr_pipeline(feats, APPROVED_LR_CONFIGS[0])
    pipe.fit(train_df[feats], train_df[TARGET_COL])

    scaler = pipe.named_steps["preprocessor"].named_transformers_["numerical"].named_steps["scaler"]
    orig_mean = scaler.mean_.copy()
    orig_scale = scaler.scale_.copy()

    # Transform val and shifted test -> scaler parameters must not change
    shifted_val = val_df[feats].copy()
    shifted_val["BMI"] = shifted_val["BMI"] + 100.0
    _ = pipe.predict_proba(shifted_val)
    assert np.allclose(scaler.mean_, orig_mean)
    assert np.allclose(scaler.scale_, orig_scale)


# ---------------------------------------------------------------------------
# 5. End-to-end synthetic execution across modes & determinism
# ---------------------------------------------------------------------------
def test_run_single_lr_experiment_modes_alignment_and_determinism(tmp_path: Path) -> None:
    proc_dir = _make_synthetic_processed_dir(tmp_path)
    art_dir1 = tmp_path / "art1"
    art_dir2 = tmp_path / "art2"

    # Primary mode
    res_p1 = run_single_lr_experiment(
        "A", mode="primary", processed_dir=proc_dir, artifacts_dir=art_dir1, save_model=False
    )
    res_p2 = run_single_lr_experiment(
        "A", mode="primary", processed_dir=proc_dir, artifacts_dir=art_dir2, save_model=False
    )
    assert res_p1["selected_configuration"]["config_id"] == res_p2["selected_configuration"]["config_id"]
    assert res_p1["test_metrics"]["pr_auc"] == res_p2["test_metrics"]["pr_auc"]
    assert res_p1["features"] == get_experiment_features("A")
    assert not (set(res_p1["features"]) & IDENTIFIER_COLS)

    pred_p = pd.read_csv(art_dir1 / "primary" / "A" / "test_predictions.csv")
    prim_test = pd.read_csv(proc_dir / "primary" / "test.csv")
    assert np.array_equal(pred_p[ROW_ID_COL].to_numpy(), prim_test[ROW_ID_COL].to_numpy())
    assert np.array_equal(pred_p["y_true"].to_numpy(), prim_test[TARGET_COL].to_numpy())

    # Sensitivity mode
    res_s = run_single_lr_experiment(
        "B-S1", mode="sensitivity", processed_dir=proc_dir, artifacts_dir=art_dir1, save_model=False
    )
    assert res_s["split_mode"] == "sensitivity"
    pred_s = pd.read_csv(art_dir1 / "sensitivity" / "B-S1" / "test_predictions.csv")
    sens_man = pd.read_csv(proc_dir / "manifests" / "sensitivity_splits.csv")
    expected_s_ids = sens_man.loc[sens_man["split_B_S1"] == "test", ROW_ID_COL].to_numpy()
    assert np.array_equal(pred_s[ROW_ID_COL].to_numpy(), expected_s_ids)

    # Dedup mode
    res_d = run_single_lr_experiment(
        "C", mode="dedup", processed_dir=proc_dir, artifacts_dir=art_dir1, save_model=False
    )
    assert res_d["split_mode"] == "dedup"
    pred_d = pd.read_csv(art_dir1 / "dedup" / "C" / "test_predictions.csv")
    dedup_test = pd.read_csv(proc_dir / "dedup" / "test.csv")
    assert np.array_equal(pred_d[DEDUP_ROW_ID_COL].to_numpy(), dedup_test[DEDUP_ROW_ID_COL].to_numpy())
    assert np.array_equal(pred_d[SOURCE_ROW_ID_COL].to_numpy(), dedup_test[SOURCE_ROW_ID_COL].to_numpy())

    # Full float64 precision: saved probabilities should not be truncated to 8 decimals
    probs_p = pred_p["y_prob"].to_numpy(dtype=np.float64)
    assert not np.allclose(probs_p, np.round(probs_p, 8), rtol=0.0, atol=1e-12)
    recalc_p = compute_ranking_and_calibration_metrics(pred_p["y_true"].to_numpy(), probs_p)
    assert recalc_p["pr_auc"] == pytest.approx(res_p1["test_metrics"]["pr_auc"], abs=1e-14)
    assert recalc_p["brier_score"] == pytest.approx(res_p1["test_metrics"]["brier_score"], abs=1e-14)


def test_runtime_environment_metadata_recorded_in_manifest(tmp_path: Path) -> None:
    env = get_runtime_environment_metadata()
    assert env == {
        "python_version": platform.python_version(),
        "scikit_learn_version": sklearn.__version__,
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "joblib_version": joblib.__version__,
    }

    proc_dir = _make_synthetic_processed_dir(tmp_path)
    dummy_raw = tmp_path / "raw_dummy.csv"
    dummy_raw.write_text("placeholder\n", encoding="utf-8")
    art_dir = tmp_path / "art_all"

    manifest = run_all_lr_experiments(
        processed_dir=proc_dir,
        artifacts_dir=art_dir,
        raw_path=dummy_raw,
        verify_raw_sha256=False,
    )
    assert manifest["environment"] == env
    saved_manifest = json.loads((art_dir / "summary" / "run_manifest.json").read_text(encoding="utf-8"))
    assert saved_manifest["environment"] == env
    for expected_key in (
        "generated_at_utc",
        "model_family",
        "random_seed",
        "raw_csv_sha256",
        "total_experiments",
        "counts_by_mode",
        "approved_configs",
        "experiments",
    ):
        assert expected_key in saved_manifest


def test_real_lr_artifacts_if_generated() -> None:
    manifest_path = DEFAULT_ARTIFACTS_DIR / "summary" / "run_manifest.json"
    if not manifest_path.exists():
        pytest.skip("Full Logistic Regression artifacts not generated yet.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["total_experiments"] == 19
    assert manifest["counts_by_mode"] == {"primary": 10, "sensitivity": 6, "dedup": 3}
    assert set(manifest["environment"].keys()) == {
        "python_version",
        "scikit_learn_version",
        "numpy_version",
        "pandas_version",
        "joblib_version",
    }

    prim_df = pd.read_csv(DEFAULT_ARTIFACTS_DIR / "summary" / "primary_summary.csv")
    sens_df = pd.read_csv(DEFAULT_ARTIFACTS_DIR / "summary" / "sensitivity_summary.csv")
    dedup_df = pd.read_csv(DEFAULT_ARTIFACTS_DIR / "summary" / "dedup_summary.csv")
    all_val_df = pd.read_csv(DEFAULT_ARTIFACTS_DIR / "summary" / "all_validation_configs.csv")

    assert len(prim_df) == 10
    assert len(sens_df) == 6
    assert len(dedup_df) == 3
    assert len(all_val_df) == 19 * 8

    c_preds = pd.read_csv(DEFAULT_ARTIFACTS_DIR / "primary" / "C" / "test_predictions.csv")
    c_summary = json.loads((DEFAULT_ARTIFACTS_DIR / "primary" / "C" / "run_summary.json").read_text(encoding="utf-8"))
    c_recalc = compute_ranking_and_calibration_metrics(
        c_preds["y_true"].to_numpy(), c_preds["y_prob"].to_numpy(dtype=np.float64)
    )
    assert c_recalc["pr_auc"] == pytest.approx(c_summary["test_metrics"]["pr_auc"], abs=1e-13)
    assert c_recalc["roc_auc"] == pytest.approx(c_summary["test_metrics"]["roc_auc"], abs=1e-13)
    assert c_recalc["brier_score"] == pytest.approx(c_summary["test_metrics"]["brier_score"], abs=1e-13)
