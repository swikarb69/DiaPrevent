"""Unit and integration tests for Phase 3 Step 6 explainability analysis."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
import xgboost as xgb

from src.data.feature_groups import ALL_FEATURES, DEMOGRAPHIC_FEATURES, HEALTH_FEATURES, LIFESTYLE_FEATURES, TARGET_COL
from src.data.preprocessing import build_linear_preprocessor, build_tree_preprocessor
import src.evaluation.explainability as exp_mod
from src.evaluation.explainability import (
    DEFAULT_EXPLAINABILITY_OUTPUT_DIR,
    aggregate_transformed_shap_to_parent,
    compute_shap_for_pipeline,
    feature_domain_group,
    map_transformed_to_parent_features,
    run_explainability_analysis,
    sample_stratified_rows,
    select_representative_local_rows,
)


def _make_synthetic_dataset(n_rows: int = 120, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "row_id": np.arange(n_rows, dtype=np.int64),
        "Smoker": rng.integers(0, 2, size=n_rows),
        "PhysActivity": rng.integers(0, 2, size=n_rows),
        "Fruits": rng.integers(0, 2, size=n_rows),
        "Veggies": rng.integers(0, 2, size=n_rows),
        "HvyAlcoholConsump": rng.integers(0, 2, size=n_rows),
        "HighBP": rng.integers(0, 2, size=n_rows),
        "HighChol": rng.integers(0, 2, size=n_rows),
        "CholCheck": rng.integers(0, 2, size=n_rows),
        "Stroke": rng.integers(0, 2, size=n_rows),
        "HeartDiseaseorAttack": rng.integers(0, 2, size=n_rows),
        "GenHlth": rng.integers(1, 6, size=n_rows),
        "MentHlth": rng.integers(0, 31, size=n_rows),
        "PhysHlth": rng.integers(0, 31, size=n_rows),
        "DiffWalk": rng.integers(0, 2, size=n_rows),
        "AnyHealthcare": rng.integers(0, 2, size=n_rows),
        "NoDocbcCost": rng.integers(0, 2, size=n_rows),
        "BMI": rng.normal(28.0, 5.0, size=n_rows).round(1),
        "Age": rng.integers(1, 14, size=n_rows),
        "Sex": rng.integers(0, 2, size=n_rows),
        "Education": rng.integers(1, 7, size=n_rows),
        "Income": rng.integers(1, 9, size=n_rows),
    })
    score = 0.8 * df["HighBP"] + 0.5 * (df["GenHlth"] - 3) + 0.08 * (df["BMI"] - 27.0) - 0.5 * df["PhysActivity"]
    prob = 1.0 / (1.0 + np.exp(-score))
    df[TARGET_COL] = (prob > 0.55).astype(np.int64)
    # Guarantee balanced enough classes for stratified sampling across synthetic slices
    for start in (0, 60, 90):
        if start + 20 <= n_rows:
            df.loc[start : start + 9, TARGET_COL] = 1
            df.loc[start + 10 : start + 19, TARGET_COL] = 0
    return df


def test_feature_domain_group_and_parent_mapping() -> None:
    for f in LIFESTYLE_FEATURES:
        assert feature_domain_group(f) == "L"
    for f in HEALTH_FEATURES:
        assert feature_domain_group(f) == "H"
    for f in DEMOGRAPHIC_FEATURES:
        assert feature_domain_group(f) == "D"
    with pytest.raises(ValueError, match="not in L, H, or D"):
        feature_domain_group("UnknownCol")

    transformed = ["Smoker", "GenHlth_1", "GenHlth_2", "Age_1", "Age_13", "BMI"]
    parents = ["Smoker", "GenHlth", "Age", "BMI"]
    mapping = map_transformed_to_parent_features(transformed, parents)
    assert mapping == {
        "Smoker": [0],
        "GenHlth": [1, 2],
        "Age": [3, 4],
        "BMI": [5],
    }

    shap_t = np.array([[0.1, 0.2, -0.5, 0.3, 0.4, -0.2]], dtype=np.float64)
    agg = aggregate_transformed_shap_to_parent(shap_t, transformed, parents)
    assert np.allclose(agg, np.array([[0.1, -0.3, 0.7, -0.2]]))

    with pytest.raises(ValueError, match="Ambiguous or unmapped transformed feature"):
        map_transformed_to_parent_features(["Smoker", "Unknown_1"], ["Smoker"])


def test_sample_stratified_rows_deterministic_and_preserves_order() -> None:
    df = _make_synthetic_dataset(100, seed=7)
    s1 = sample_stratified_rows(df, n_samples=25, seed=42)
    s2 = sample_stratified_rows(df, n_samples=25, seed=42)
    pd.testing.assert_frame_equal(s1, s2)
    assert len(s1) == 25
    assert set(s1[TARGET_COL].unique()) == {0, 1}
    assert s1["row_id"].is_monotonic_increasing


def test_compute_shap_additivity_for_all_three_model_families() -> None:
    df = _make_synthetic_dataset(120, seed=42)
    features = list(ALL_FEATURES)
    X_train = df.iloc[:80][features]
    y_train = df.iloc[:80][TARGET_COL]
    X_bg = df.iloc[:30][features]
    X_ex = df.iloc[80:100][features]

    xgb_pipe = Pipeline([
        ("preprocessor", build_tree_preprocessor(features)),
        (
            "model",
            xgb.XGBClassifier(
                n_estimators=10,
                max_depth=3,
                learning_rate=0.1,
                eval_metric="aucpr",
                tree_method="hist",
                random_state=42,
                n_jobs=1,
            ),
        ),
    ]).fit(X_train, y_train)
    xgb_res = compute_shap_for_pipeline(xgb_pipe, "xgboost", features, X_bg, X_ex)
    assert xgb_res["shap_parent"].shape == (20, len(features))
    assert xgb_res["output_scale"] == "log_odds_raw"
    assert xgb_res["max_additivity_error_parent"] < 1e-4

    rf_pipe = Pipeline([
        ("preprocessor", build_tree_preprocessor(features)),
        (
            "model",
            RandomForestClassifier(n_estimators=10, max_depth=4, random_state=42, n_jobs=1),
        ),
    ]).fit(X_train, y_train)
    rf_res = compute_shap_for_pipeline(rf_pipe, "random_forest", features, X_bg, X_ex)
    assert rf_res["shap_parent"].shape == (20, len(features))
    assert rf_res["output_scale"] == "probability"
    assert rf_res["max_additivity_error_parent"] < 1e-5

    lr_pipe = Pipeline([
        ("preprocessor", build_linear_preprocessor(features)),
        ("model", LogisticRegression(max_iter=500, random_state=42)),
    ]).fit(X_train, y_train)
    lr_res = compute_shap_for_pipeline(lr_pipe, "logistic_regression", features, X_bg, X_ex)
    assert lr_res["shap_parent"].shape == (20, len(features))
    assert len(lr_res["transformed_names"]) > len(features)
    assert lr_res["output_scale"] == "log_odds_decision_function"
    assert lr_res["max_additivity_error_parent"] < 1e-10
    assert lr_res["max_additivity_error_transformed"] < 1e-10


def test_select_representative_local_rows() -> None:
    preds_df = pd.DataFrame({
        "row_id": [10, 11, 12, 13, 14, 15, 16],
        "y_true": [1, 1, 0, 0, 1, 0, 1],
        "y_prob": [0.90, 0.20, 0.80, 0.05, 0.70, 0.30, 0.95],
        "y_pred_tau_f1": [1, 0, 1, 0, 1, 0, 1],
    })
    # Add third TN row so unique median TN is index 1 (row 17 with 0.15)
    preds_df = pd.concat([
        preds_df,
        pd.DataFrame({"row_id": [17], "y_true": [0], "y_prob": [0.15], "y_pred_tau_f1": [0]}),
    ], ignore_index=True)
    selected = select_representative_local_rows(preds_df, threshold_col="y_pred_tau_f1")
    assert selected == {
        "TP": 10,
        "TN": 17,
        "FP": 12,
        "FN": 11,
    }


def test_synthetic_end_to_end_explainability_runner_is_deterministic(tmp_path: Path) -> None:
    df = _make_synthetic_dataset(150, seed=99)
    features = list(ALL_FEATURES)
    train_df = df.iloc[:60].copy()
    val_df = df.iloc[60:90].copy()
    test_df = df.iloc[90:].copy()

    processed_dir = tmp_path / "processed"
    primary_dir = processed_dir / "primary"
    manifests_dir = processed_dir / "manifests"
    primary_dir.mkdir(parents=True)
    manifests_dir.mkdir(parents=True)

    train_df.to_csv(primary_dir / "train.csv", index=False)
    val_df.to_csv(primary_dir / "val.csv", index=False)
    test_df.to_csv(primary_dir / "test.csv", index=False)

    artifacts_dir = tmp_path / "artifacts"
    out_dir_1 = tmp_path / "out1"
    out_dir_2 = tmp_path / "out2"

    subset_targets = (
        ("xgboost", "primary", "C"),
        ("random_forest", "primary", "C"),
        ("logistic_regression", "primary", "C"),
    )

    for family in ("xgboost", "random_forest", "logistic_regression"):
        exp_dir = artifacts_dir / family / "primary" / "C"
        exp_dir.mkdir(parents=True)
        if family == "xgboost":
            pipe = Pipeline([
                ("preprocessor", build_tree_preprocessor(features)),
                ("model", xgb.XGBClassifier(n_estimators=8, max_depth=3, random_state=42, n_jobs=1)),
            ]).fit(train_df[features], train_df[TARGET_COL])
        elif family == "random_forest":
            pipe = Pipeline([
                ("preprocessor", build_tree_preprocessor(features)),
                ("model", RandomForestClassifier(n_estimators=8, max_depth=4, random_state=42, n_jobs=1)),
            ]).fit(train_df[features], train_df[TARGET_COL])
        else:
            pipe = Pipeline([
                ("preprocessor", build_linear_preprocessor(features)),
                ("model", LogisticRegression(max_iter=500, random_state=42)),
            ]).fit(train_df[features], train_df[TARGET_COL])
        joblib.dump(pipe, exp_dir / "model.joblib")

        probs = pipe.predict_proba(test_df[features])[:, 1]
        y_pred_f1 = (probs >= 0.45).astype(int)
        preds_df = pd.DataFrame({
            "row_id": test_df["row_id"].to_numpy(),
            "y_true": test_df[TARGET_COL].to_numpy(),
            "y_prob": probs,
            "y_pred_tau_f1": y_pred_f1,
            "y_pred_tau_screen": (probs >= 0.30).astype(int),
            "y_pred_ref_050": (probs >= 0.50).astype(int),
        })
        pos_idx = preds_df.index[preds_df["y_true"] == 1]
        preds_df.loc[pos_idx[0], "y_pred_tau_f1"] = 1
        preds_df.loc[pos_idx[1], "y_pred_tau_f1"] = 0
        neg_idx = preds_df.index[preds_df["y_true"] == 0]
        preds_df.loc[neg_idx[0], "y_pred_tau_f1"] = 0
        preds_df.loc[neg_idx[1], "y_pred_tau_f1"] = 1
        preds_df.to_csv(exp_dir / "test_predictions.csv", index=False)
        (exp_dir / "run_summary.json").write_text(
            json.dumps({
                "selected_configuration": {"config_id": f"{family}_synth"},
                "val_metrics": {"pr_auc": 0.5},
                "thresholds": {"tau_f1": {"threshold": 0.45}, "tau_screen": {"threshold": 0.30}},
            }),
            encoding="utf-8",
        )

    orig_targets = exp_mod.EXPLAINABILITY_TARGETS
    try:
        exp_mod.EXPLAINABILITY_TARGETS = subset_targets
        m1 = run_explainability_analysis(
            artifacts_dir=artifacts_dir,
            processed_dir=processed_dir,
            output_dir=out_dir_1,
            background_size=20,
            explain_size_fast=25,
            explain_size_rf=25,
            seed=42,
            generate_plots=True,
        )
        m2 = run_explainability_analysis(
            artifacts_dir=artifacts_dir,
            processed_dir=processed_dir,
            output_dir=out_dir_2,
            background_size=20,
            explain_size_fast=25,
            explain_size_rf=25,
            seed=42,
            generate_plots=False,
        )
    finally:
        exp_mod.EXPLAINABILITY_TARGETS = orig_targets

    assert m1["total_models_explained"] == 3
    assert len(m1["generated_figures"]) == 8
    assert (out_dir_1 / "shap_values_primary_c.npz").exists()
    assert (out_dir_1 / "feature_correlations_primary_c.csv").exists()
    pd.testing.assert_frame_equal(
        pd.read_csv(out_dir_1 / "global_feature_importance.csv"),
        pd.read_csv(out_dir_2 / "global_feature_importance.csv"),
    )
    pd.testing.assert_frame_equal(
        pd.read_csv(out_dir_1 / "feature_group_shap_summary.csv"),
        pd.read_csv(out_dir_2 / "feature_group_shap_summary.csv"),
    )
    pd.testing.assert_frame_equal(
        pd.read_csv(out_dir_1 / "local_explanations_primary_c.csv"),
        pd.read_csv(out_dir_2 / "local_explanations_primary_c.csv"),
    )


def test_real_explainability_artifacts_if_generated() -> None:
    manifest_path = DEFAULT_EXPLAINABILITY_OUTPUT_DIR / "explainability_manifest.json"
    if not manifest_path.exists():
        pytest.skip("Real Phase 3 explainability artifacts not yet generated.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["total_models_explained"] == 13
    assert len(manifest["model_runs"]) == 13
    for run_rec in manifest["model_runs"]:
        assert run_rec["n_background"] == 100
        assert run_rec["max_additivity_error_parent"] < 1e-3
        assert run_rec["max_additivity_error_transformed"] < 1e-3

    global_df = pd.read_csv(DEFAULT_EXPLAINABILITY_OUTPUT_DIR / "global_feature_importance.csv")
    group_df = pd.read_csv(DEFAULT_EXPLAINABILITY_OUTPUT_DIR / "feature_group_shap_summary.csv")
    local_sel_df = pd.read_csv(DEFAULT_EXPLAINABILITY_OUTPUT_DIR / "local_selected_observations.csv")
    assert len(global_df) > 0
    assert len(group_df) > 0
    assert len(local_sel_df) == 4
