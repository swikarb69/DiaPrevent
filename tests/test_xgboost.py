"""Automated unit and integration tests for Phase 3 Step 4 (XGBoost)."""

from __future__ import annotations

import json
import platform
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
import sklearn
import xgboost as xgb
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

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
)
from src.models.xgboost import (
    APPROVED_XGB_CONFIGS,
    DEFAULT_ARTIFACTS_DIR,
    DEDUP_EXPERIMENTS,
    OWN_SIG_SENSITIVITY_EXPERIMENTS,
    PRIMARY_EXPERIMENTS,
    XGBoostConfig,
    _extract_positive_probs,
    build_xgb_pipeline,
    compute_train_pos_weight,
    get_runtime_environment_metadata,
    resolve_scale_pos_weight,
    run_all_xgb_experiments,
    run_single_xgb_experiment,
    select_best_xgb_validation_config,
)


def _make_synthetic_processed_dir(tmp_path: Path) -> Path:
    """Create a small deterministic Phase-2-structured processed directory in tmp_path."""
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
    logits = -2.2 + 1.1 * df["HighBP"] + 0.06 * (df["BMI"] - 25) + 0.4 * (df["GenHlth"] - 2)
    probs = 1.0 / (1.0 + np.exp(-logits))
    df[TARGET_COL] = (rng.random(n_rows) < probs).astype(np.int64)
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
# 1. Exact eight approved configurations & training pos_weight computation
# ---------------------------------------------------------------------------
def test_exact_eight_approved_xgb_configs_and_pos_weight() -> None:
    assert len(APPROVED_XGB_CONFIGS) == 8
    observed = [(c.max_depth, c.learning_rate, c.scale_pos_weight_mode) for c in APPROVED_XGB_CONFIGS]
    expected = [
        (3, 0.05, "unit"),
        (3, 0.05, "train_ratio"),
        (3, 0.1, "unit"),
        (3, 0.1, "train_ratio"),
        (5, 0.05, "unit"),
        (5, 0.05, "train_ratio"),
        (5, 0.1, "unit"),
        (5, 0.1, "train_ratio"),
    ]
    assert observed == expected
    for cfg in APPROVED_XGB_CONFIGS:
        assert cfg.n_estimators == 300
        assert cfg.subsample == 0.8
        assert cfg.colsample_bytree == 0.8
        assert cfg.eval_metric == "aucpr"
        assert cfg.random_state == RANDOM_SEED

    assert len(PRIMARY_EXPERIMENTS) == 10
    assert len(OWN_SIG_SENSITIVITY_EXPERIMENTS) == 6
    assert len(DEDUP_EXPERIMENTS) == 3

    y_tr = np.array([0, 0, 0, 0, 0, 0, 1, 1])
    assert pytest.approx(compute_train_pos_weight(y_tr)) == 3.0
    assert resolve_scale_pos_weight(APPROVED_XGB_CONFIGS[0], y_tr) == 1.0
    assert pytest.approx(resolve_scale_pos_weight(APPROVED_XGB_CONFIGS[1], y_tr)) == 3.0


# ---------------------------------------------------------------------------
# 2. Tree preprocessing, feature-column integrity & positive class handling
# ---------------------------------------------------------------------------
def test_tree_pipeline_preserves_native_codes_and_fits_train_only(tmp_path: Path) -> None:
    proc_dir = _make_synthetic_processed_dir(tmp_path)
    train_df = pd.read_csv(proc_dir / "primary" / "train.csv")
    val_df = pd.read_csv(proc_dir / "primary" / "val.csv")
    feats = get_experiment_features("C")

    cfg = XGBoostConfig(
        config_id="xgb_test_fast",
        max_depth=3,
        learning_rate=0.1,
        scale_pos_weight_mode="unit",
        n_estimators=20,
        n_jobs=1,
    )
    pipe = build_xgb_pipeline(feats, cfg, scale_pos_weight=1.0)
    assert isinstance(pipe, Pipeline)
    assert isinstance(pipe.named_steps["preprocessor"], ColumnTransformer)

    pipe.fit(train_df[feats], train_df[TARGET_COL])
    prep = pipe.named_steps["preprocessor"]
    assert list(prep.feature_names_in_) == feats
    assert len(prep.get_feature_names_out()) == 21
    assert set(prep.get_feature_names_out()) == set(feats)

    num_imputer = prep.named_transformers_["numerical"].named_steps["imputer"]
    orig_stats = num_imputer.statistics_.copy()

    shifted_val = val_df[feats].copy()
    shifted_val["BMI"] = shifted_val["BMI"] + 100.0
    xt_val = prep.transform(shifted_val)
    assert xt_val.shape == (len(val_df), 21)
    assert xt_val[0, list(prep.get_feature_names_out()).index("BMI")] == shifted_val.iloc[0]["BMI"]
    _ = _extract_positive_probs(pipe, shifted_val)
    assert np.allclose(num_imputer.statistics_, orig_stats)


def test_extract_positive_probs_rejects_missing_positive_class(tmp_path: Path) -> None:
    proc_dir = _make_synthetic_processed_dir(tmp_path)
    train_df = pd.read_csv(proc_dir / "primary" / "train.csv")
    feats = get_experiment_features("D0")
    cfg = XGBoostConfig("xgb_fast", max_depth=3, learning_rate=0.1, scale_pos_weight_mode="unit", n_estimators=10, n_jobs=1)
    pipe = build_xgb_pipeline(feats, cfg, scale_pos_weight=1.0)
    pipe.fit(train_df[feats], np.zeros(len(train_df), dtype=np.int64))
    with pytest.raises(ValueError, match="Positive class 1 missing"):
        _extract_positive_probs(pipe, train_df[feats])


# ---------------------------------------------------------------------------
# 3. Deterministic config selection tie-breakers & metric/threshold checks
# ---------------------------------------------------------------------------
def test_deterministic_xgb_config_selection_tie_breakers() -> None:
    # PR-AUC & ROC-AUC tie -> lower Brier -> shallower max_depth -> smaller lr -> unit weight -> largest config_id
    candidates = [
        {
            "config_id": "xgb_d5_lr0.1_balanced",
            "config": {"config_id": "xgb_d5_lr0.1_balanced", "max_depth": 5, "learning_rate": 0.1, "scale_pos_weight_mode": "train_ratio"},
            "val_ranking": {"pr_auc": 0.44, "roc_auc": 0.83, "brier_score": 0.16},
        },
        {
            "config_id": "xgb_d5_lr0.1_unweighted",
            "config": {"config_id": "xgb_d5_lr0.1_unweighted", "max_depth": 5, "learning_rate": 0.1, "scale_pos_weight_mode": "unit"},
            "val_ranking": {"pr_auc": 0.44, "roc_auc": 0.83, "brier_score": 0.10},
        },
        {
            "config_id": "xgb_d3_lr0.1_unweighted",
            "config": {"config_id": "xgb_d3_lr0.1_unweighted", "max_depth": 3, "learning_rate": 0.1, "scale_pos_weight_mode": "unit"},
            "val_ranking": {"pr_auc": 0.44, "roc_auc": 0.83, "brier_score": 0.10},
        },
        {
            "config_id": "xgb_d3_lr0.05_unweighted",
            "config": {"config_id": "xgb_d3_lr0.05_unweighted", "max_depth": 3, "learning_rate": 0.05, "scale_pos_weight_mode": "unit"},
            "val_ranking": {"pr_auc": 0.44, "roc_auc": 0.83, "brier_score": 0.10},
        },
    ]
    assert select_best_xgb_validation_config(candidates)["config_id"] == "xgb_d3_lr0.05_unweighted"

    full_tie = [
        {
            "config_id": "xgb_alpha",
            "config": {"config_id": "xgb_alpha", "max_depth": 3, "learning_rate": 0.05, "scale_pos_weight_mode": "unit"},
            "val_ranking": {"pr_auc": 0.44, "roc_auc": 0.83, "brier_score": 0.10},
        },
        {
            "config_id": "xgb_zeta",
            "config": {"config_id": "xgb_zeta", "max_depth": 3, "learning_rate": 0.05, "scale_pos_weight_mode": "unit"},
            "val_ranking": {"pr_auc": 0.44, "roc_auc": 0.83, "brier_score": 0.10},
        },
    ]
    assert select_best_xgb_validation_config(full_tie)["config_id"] == "xgb_zeta"


def test_metrics_and_thresholds_consistency() -> None:
    y_true = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    y_prob = np.array([0.85, 0.70, 0.55, 0.30, 0.45, 0.25, 0.15, 0.05])
    assert select_f1_threshold(y_true, y_prob, threshold_grid=(0.40, 0.50, 0.60))["threshold"] == 0.50
    scr_res = select_screening_threshold(y_true, y_prob, min_recall=0.75, threshold_grid=(0.30, 0.50, 0.70))
    assert scr_res["feasible_recall_target"] is True
    assert scr_res["threshold"] == 0.50
    m = compute_classification_metrics(y_true, y_prob, threshold=0.50)
    assert m["confusion_matrix"] == [[4, 0], [1, 3]]


# ---------------------------------------------------------------------------
# 4. End-to-end synthetic execution, full precision, runtime metadata & determinism
# ---------------------------------------------------------------------------
def test_run_single_and_all_xgb_experiments_synthetic(tmp_path: Path) -> None:
    proc_dir = _make_synthetic_processed_dir(tmp_path)
    fast_configs = (
        XGBoostConfig("xgb_d3_lr0.05_unweighted", max_depth=3, learning_rate=0.05, scale_pos_weight_mode="unit", n_estimators=20, n_jobs=1),
        XGBoostConfig("xgb_d3_lr0.05_balanced", max_depth=3, learning_rate=0.05, scale_pos_weight_mode="train_ratio", n_estimators=20, n_jobs=1),
    )

    art1 = tmp_path / "art1"
    art2 = tmp_path / "art2"
    res1 = run_single_xgb_experiment(
        "A", mode="primary", processed_dir=proc_dir, artifacts_dir=art1, configs=fast_configs, save_model=True
    )
    res2 = run_single_xgb_experiment(
        "A", mode="primary", processed_dir=proc_dir, artifacts_dir=art2, configs=fast_configs, save_model=False
    )
    assert res1["selected_configuration"]["config_id"] == res2["selected_configuration"]["config_id"]
    assert res1["test_metrics"]["pr_auc"] == res2["test_metrics"]["pr_auc"]
    assert res1["features"] == get_experiment_features("A")
    assert not (set(res1["features"]) & IDENTIFIER_COLS)

    prim_train = pd.read_csv(proc_dir / "primary" / "train.csv")
    expected_pos_w = compute_train_pos_weight(prim_train[TARGET_COL])
    assert res1["train_pos_weight_ratio"] == pytest.approx(expected_pos_w, abs=1e-12)

    # Full float64 precision & exact ID alignment
    pred_p = pd.read_csv(art1 / "primary" / "A" / "test_predictions.csv")
    prim_test = pd.read_csv(proc_dir / "primary" / "test.csv")
    assert np.array_equal(pred_p[ROW_ID_COL].to_numpy(), prim_test[ROW_ID_COL].to_numpy())
    assert np.array_equal(pred_p["y_true"].to_numpy(), prim_test[TARGET_COL].to_numpy())

    probs_p = pred_p["y_prob"].to_numpy(dtype=np.float64)
    assert not np.allclose(probs_p, np.round(probs_p, 8), rtol=0.0, atol=1e-12)
    recalc = compute_ranking_and_calibration_metrics(pred_p["y_true"].to_numpy(), probs_p)
    assert recalc["pr_auc"] == pytest.approx(res1["test_metrics"]["pr_auc"], abs=1e-14)
    assert recalc["roc_auc"] == pytest.approx(res1["test_metrics"]["roc_auc"], abs=1e-14)
    assert recalc["brier_score"] == pytest.approx(res1["test_metrics"]["brier_score"], abs=1e-14)

    # Verify saved model.joblib reloads cleanly and matches float64 probabilities (xgboost predicts float32 natively)
    loaded_pipe = joblib.load(art1 / "primary" / "A" / "model.joblib")
    re_probs = _extract_positive_probs(loaded_pipe, prim_test[get_experiment_features("A")])
    assert np.allclose(re_probs, probs_p, rtol=0.0, atol=1e-7)

    # Full 19-experiment runner in tmp_path + runtime environment metadata
    dummy_raw = tmp_path / "raw_dummy.csv"
    dummy_raw.write_text("placeholder\n", encoding="utf-8")
    art_all = tmp_path / "art_all"
    manifest = run_all_xgb_experiments(
        processed_dir=proc_dir,
        artifacts_dir=art_all,
        raw_path=dummy_raw,
        verify_raw_sha256=False,
        configs=fast_configs,
        save_model=False,
    )
    env = get_runtime_environment_metadata()
    assert env == {
        "python_version": platform.python_version(),
        "scikit_learn_version": sklearn.__version__,
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "joblib_version": joblib.__version__,
        "xgboost_version": xgb.__version__,
    }
    assert manifest["environment"] == env
    assert manifest["total_experiments"] == 19
    assert manifest["counts_by_mode"] == {"primary": 10, "sensitivity": 6, "dedup": 3}


def test_real_xgb_artifacts_if_generated() -> None:
    manifest_path = DEFAULT_ARTIFACTS_DIR / "summary" / "run_manifest.json"
    if not manifest_path.exists():
        pytest.skip("Full XGBoost artifacts not generated yet.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["total_experiments"] == 19
    assert manifest["counts_by_mode"] == {"primary": 10, "sensitivity": 6, "dedup": 3}
    assert set(manifest["environment"].keys()) == {
        "python_version",
        "scikit_learn_version",
        "numpy_version",
        "pandas_version",
        "joblib_version",
        "xgboost_version",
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
