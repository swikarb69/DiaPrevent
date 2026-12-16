"""Phase 3, Step 2: Reproducible Logistic Regression baseline across approved experiments.

Implements the exact eight Logistic Regression configurations specified in
``reports/phase3_modeling_protocol.md`` (Section 8), with training-only
preprocessing, validation-only hyperparameter & threshold selection, and
single-pass locked test-set evaluation.
"""

from __future__ import annotations

import argparse
import json
import platform
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from src.data.feature_groups import (
    DEDUP_ROW_ID_COL,
    EXPERIMENTS,
    IDENTIFIER_COLS,
    RANDOM_SEED,
    ROW_ID_COL,
    SENSITIVITY_SPLIT_EXPERIMENTS,
    SOURCE_ROW_ID_COL,
    TARGET_COL,
    get_experiment_features,
    validate_feature_columns,
)
from src.data.prepare_datasets import DEFAULT_PROCESSED_DIR, load_experiment_splits
from src.data.preprocessing import build_linear_preprocessor
from src.data.validation import DEFAULT_RAW_DATA_PATH, EXPECTED_RAW_SHA256, REPO_ROOT, compute_file_sha256
from src.evaluation.metrics import (
    compute_ranking_and_calibration_metrics,
    evaluate_all_metrics,
)
from src.evaluation.thresholds import TIE_EPS, select_validation_thresholds

MODEL_FAMILY = "logistic_regression"
DEFAULT_ARTIFACTS_DIR = REPO_ROOT / "artifacts" / "phase3" / "logistic_regression"


def get_runtime_environment_metadata() -> dict[str, str]:
    """Return actual runtime versions for Python and core modeling libraries."""
    return {
        "python_version": platform.python_version(),
        "scikit_learn_version": sklearn.__version__,
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "joblib_version": joblib.__version__,
    }

PRIMARY_EXPERIMENTS: tuple[str, ...] = (
    "D0",
    "A0",
    "B0",
    "A",
    "B",
    "C",
    "B-S1",
    "C-S1",
    "B-S2",
    "C-S2",
)
OWN_SIG_SENSITIVITY_EXPERIMENTS: tuple[str, ...] = SENSITIVITY_SPLIT_EXPERIMENTS
DEDUP_EXPERIMENTS: tuple[str, ...] = ("A", "B", "C")


@dataclass(frozen=True)
class LogisticRegressionConfig:
    """Single approved Logistic Regression hyperparameter configuration."""

    config_id: str
    C: float
    class_weight: str | None
    solver: str = "lbfgs"
    max_iter: int = 1000
    random_state: int = RANDOM_SEED


def get_approved_lr_configs() -> tuple[LogisticRegressionConfig, ...]:
    """Return the exact eight approved Logistic Regression configurations (Section 8)."""
    configs: list[LogisticRegressionConfig] = []
    for c_val in (0.01, 0.1, 1.0, 10.0):
        for cw in (None, "balanced"):
            cw_label = "balanced" if cw == "balanced" else "unweighted"
            configs.append(
                LogisticRegressionConfig(
                    config_id=f"lr_c{c_val}_{cw_label}",
                    C=c_val,
                    class_weight=cw,
                )
            )
    return tuple(configs)


APPROVED_LR_CONFIGS: tuple[LogisticRegressionConfig, ...] = get_approved_lr_configs()


def build_lr_pipeline(
    feature_cols: list[str] | tuple[str, ...],
    config: LogisticRegressionConfig,
) -> Pipeline:
    """Construct an unfitted preprocessing + LogisticRegression Pipeline."""
    validated_cols = validate_feature_columns(list(feature_cols))
    preprocessor = build_linear_preprocessor(
        feature_cols=validated_cols,
        bmi_scaler="standard",
        add_health_day_indicators=False,
    )
    estimator = LogisticRegression(
        C=config.C,
        class_weight=config.class_weight,
        solver=config.solver,
        max_iter=config.max_iter,
        random_state=config.random_state,
    )
    return Pipeline([
        ("preprocessor", preprocessor),
        ("model", estimator),
    ])


def _extract_positive_probs(pipeline: Pipeline, X: pd.DataFrame) -> np.ndarray:
    """Return predicted probabilities for positive class Diabetes_binary == 1."""
    model = pipeline.named_steps["model"]
    classes = list(model.classes_)
    if 1 not in classes:
        raise ValueError(f"Positive class 1 missing from fitted model classes: {classes}")
    pos_idx = classes.index(1)
    probs = pipeline.predict_proba(X)[:, pos_idx]
    return np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)


def select_best_validation_config(
    config_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Select the winning configuration strictly by validation PR-AUC + tie-breakers.

    Tie-breaking order:
    1. Higher validation PR-AUC.
    2. Higher validation ROC-AUC.
    3. Lower validation Brier score.
    4. Stronger L2 regularization (smaller C).
    5. Unweighted (class_weight is None) before balanced.
    6. Lexicographically largest config_id.
    """
    if not config_results:
        raise ValueError("config_results cannot be empty.")

    def _selection_key(rec: dict[str, Any]) -> tuple[int, int, int, float, int, str]:
        pr_auc = rec["val_ranking"]["pr_auc"]
        roc_auc = rec["val_ranking"]["roc_auc"]
        brier = rec["val_ranking"]["brier_score"]
        if pr_auc is None or roc_auc is None:
            raise ValueError(f"Validation PR-AUC/ROC-AUC undefined for config {rec['config_id']}.")
        cfg = rec["config"]
        is_unweighted = 1 if cfg["class_weight"] is None else 0
        # Tuple max selects lexicographically largest config_id if earlier keys tie.
        return (
            round(pr_auc / TIE_EPS),
            round(roc_auc / TIE_EPS),
            -round(brier / TIE_EPS),
            -float(cfg["C"]),
            is_unweighted,
            cfg["config_id"],
        )

    return max(config_results, key=_selection_key)


def _load_test_identifiers(
    experiment_id: str,
    mode: Literal["primary", "sensitivity", "dedup"],
    y_test: pd.Series,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> pd.DataFrame:
    """Load row traceability identifiers for the test split and assert target alignment."""
    if mode == "primary":
        id_df = pd.read_csv(
            processed_dir / "primary" / "test.csv",
            usecols=[ROW_ID_COL, TARGET_COL],
        )
    elif mode == "dedup":
        id_df = pd.read_csv(
            processed_dir / "dedup" / "test.csv",
            usecols=[DEDUP_ROW_ID_COL, SOURCE_ROW_ID_COL, TARGET_COL],
        )
    elif mode == "sensitivity":
        spec = EXPERIMENTS[experiment_id]
        assert spec.manifest_column is not None
        sens_manifest = pd.read_csv(
            processed_dir / "manifests" / "sensitivity_splits.csv",
            usecols=[ROW_ID_COL, TARGET_COL, spec.manifest_column],
        )
        id_df = (
            sens_manifest.loc[sens_manifest[spec.manifest_column] == "test", [ROW_ID_COL, TARGET_COL]]
            .reset_index(drop=True)
        )
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    if len(id_df) != len(y_test):
        raise AssertionError(
            f"Test identifier length ({len(id_df)}) != y_test length ({len(y_test)}) "
            f"for {mode}/{experiment_id}."
        )
    if not np.array_equal(id_df[TARGET_COL].to_numpy(), y_test.to_numpy()):
        raise AssertionError(f"Test target alignment mismatch for {mode}/{experiment_id}.")

    return id_df.drop(columns=[TARGET_COL])


def _class_counts_dict(y: pd.Series | np.ndarray) -> dict[str, Any]:
    """Summarize class counts and positive percentage."""
    arr = np.asarray(y, dtype=np.int64)
    n_total = int(len(arr))
    n_pos = int(arr.sum())
    n_neg = n_total - n_pos
    return {
        "rows": n_total,
        "class_0": n_neg,
        "class_1": n_pos,
        "positive_pct": round(float(n_pos / n_total * 100.0), 4),
    }


def run_single_lr_experiment(
    experiment_id: str,
    mode: Literal["primary", "sensitivity", "dedup"],
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR,
    configs: tuple[LogisticRegressionConfig, ...] = APPROVED_LR_CONFIGS,
    save_model: bool = True,
) -> dict[str, Any]:
    """Execute the full validation-selection and single-pass test evaluation for one experiment."""
    exp_start = time.perf_counter()
    features = get_experiment_features(experiment_id)
    assert not (set(features) & IDENTIFIER_COLS), "Identifiers must never enter model features."

    X_train, y_train, X_val, y_val, X_test, y_test = load_experiment_splits(
        experiment_id=experiment_id,
        mode=mode,
        processed_dir=processed_dir,
    )
    test_ids_df = _load_test_identifiers(
        experiment_id=experiment_id,
        mode=mode,
        y_test=y_test,
        processed_dir=processed_dir,
    )

    # Stage 1: Fit all approved configs on train and evaluate on val ONLY
    val_config_results: list[dict[str, Any]] = []
    for cfg in configs:
        t0 = time.perf_counter()
        pipe = build_lr_pipeline(features, cfg)
        pipe.fit(X_train, y_train)
        y_prob_val = _extract_positive_probs(pipe, X_val)
        val_ranking = compute_ranking_and_calibration_metrics(y_val, y_prob_val)
        fit_val_sec = round(time.perf_counter() - t0, 4)

        lr_model = pipe.named_steps["model"]
        val_config_results.append({
            "config_id": cfg.config_id,
            "config": asdict(cfg),
            "n_iter": [int(x) for x in np.atleast_1d(lr_model.n_iter_)],
            "fit_and_val_sec": fit_val_sec,
            "val_ranking": val_ranking,
        })

    # Stage 2: Select winning configuration strictly on validation PR-AUC + tie-breakers
    winner_entry = select_best_validation_config(val_config_results)
    winner_cfg = LogisticRegressionConfig(**winner_entry["config"])

    # Stage 3: Refit selected pipeline strictly on training data and select val thresholds
    refit_t0 = time.perf_counter()
    selected_pipeline = build_lr_pipeline(features, winner_cfg)
    selected_pipeline.fit(X_train, y_train)
    y_prob_val_sel = _extract_positive_probs(selected_pipeline, X_val)
    val_thresholds_bundle = select_validation_thresholds(y_val, y_prob_val_sel, min_recall=0.75)
    val_full_metrics = evaluate_all_metrics(
        y_val, y_prob_val_sel, val_thresholds_bundle["thresholds_map"]
    )

    # Stage 4: Single-pass frozen test evaluation using validation-selected thresholds
    y_prob_test = _extract_positive_probs(selected_pipeline, X_test)
    test_full_metrics = evaluate_all_metrics(
        y_test, y_prob_test, val_thresholds_bundle["thresholds_map"]
    )
    refit_and_eval_sec = round(time.perf_counter() - refit_t0, 4)
    total_sec = round(time.perf_counter() - exp_start, 4)

    # Save reproducible outputs under artifacts_dir/<mode>/<experiment_id>/
    exp_dir = artifacts_dir / mode / experiment_id
    exp_dir.mkdir(parents=True, exist_ok=True)

    (exp_dir / "validation_configs.json").write_text(
        json.dumps(val_config_results, indent=2),
        encoding="utf-8",
    )

    if save_model:
        joblib.dump(selected_pipeline, exp_dir / "model.joblib")

    tau_f1 = val_thresholds_bundle["tau_f1"]["threshold"]
    tau_screen = val_thresholds_bundle["tau_screen"]["threshold"]
    pred_df = test_ids_df.copy()
    pred_df["y_true"] = y_test.to_numpy(dtype=np.int64)
    pred_df["y_prob"] = np.asarray(y_prob_test, dtype=np.float64)
    pred_df["y_pred_tau_f1"] = (y_prob_test >= tau_f1).astype(np.int64)
    pred_df["y_pred_tau_screen"] = (y_prob_test >= tau_screen).astype(np.int64)
    pred_df["y_pred_ref_050"] = (y_prob_test >= 0.50).astype(np.int64)
    pred_df.to_csv(exp_dir / "test_predictions.csv", index=False)

    selection_rationale = (
        f"Selected '{winner_cfg.config_id}' by highest validation PR-AUC "
        f"({winner_entry['val_ranking']['pr_auc']:.6f}) among {len(configs)} approved configurations."
    )

    run_summary: dict[str, Any] = {
        "experiment_id": experiment_id,
        "model_family": MODEL_FAMILY,
        "split_mode": mode,
        "random_seed": RANDOM_SEED,
        "features": features,
        "num_features": len(features),
        "preprocessing": {
            "factory": "build_linear_preprocessor",
            "bmi_scaler": "standard",
            "add_health_day_indicators": False,
            "ordinal_encoding": "OneHotEncoder(handle_unknown='ignore', drop=None)",
        },
        "partitions": {
            "train": _class_counts_dict(y_train),
            "val": _class_counts_dict(y_val),
            "test": _class_counts_dict(y_test),
        },
        "selected_configuration": {
            **winner_entry["config"],
            "n_iter": [int(x) for x in np.atleast_1d(selected_pipeline.named_steps["model"].n_iter_)],
            "selection_rationale": selection_rationale,
        },
        "threshold_selection": {
            "tau_f1": {
                "threshold": tau_f1,
                "val_precision": val_thresholds_bundle["tau_f1"]["metrics"]["precision"],
                "val_recall": val_thresholds_bundle["tau_f1"]["metrics"]["recall"],
                "val_f1": val_thresholds_bundle["tau_f1"]["metrics"]["f1"],
                "val_specificity": val_thresholds_bundle["tau_f1"]["metrics"]["specificity"],
            },
            "tau_screen": {
                "threshold": tau_screen,
                "min_recall_target": 0.75,
                "feasible_recall_target": val_thresholds_bundle["tau_screen"]["feasible_recall_target"],
                "fallback_applied": val_thresholds_bundle["tau_screen"]["fallback_applied"],
                "val_precision": val_thresholds_bundle["tau_screen"]["metrics"]["precision"],
                "val_recall": val_thresholds_bundle["tau_screen"]["metrics"]["recall"],
                "val_f1": val_thresholds_bundle["tau_screen"]["metrics"]["f1"],
                "val_specificity": val_thresholds_bundle["tau_screen"]["metrics"]["specificity"],
            },
            "ref_0.50": {"threshold": 0.50},
        },
        "val_metrics": val_full_metrics,
        "test_metrics": test_full_metrics,
        "execution_time_sec": {
            "selected_refit_and_eval": refit_and_eval_sec,
            "total_experiment": total_sec,
        },
    }
    (exp_dir / "run_summary.json").write_text(
        json.dumps(run_summary, indent=2),
        encoding="utf-8",
    )
    return run_summary


def _flatten_summary_row(run_summary: dict[str, Any]) -> dict[str, Any]:
    """Flatten nested run_summary into a clean tabular comparison row."""
    cfg = run_summary["selected_configuration"]
    th = run_summary["threshold_selection"]
    vm = run_summary["val_metrics"]
    tm = run_summary["test_metrics"]

    tm_f1 = tm["thresholded"]["tau_f1"]
    tm_scr = tm["thresholded"]["tau_screen"]
    tm_ref = tm["thresholded"]["ref_0.50"]

    return {
        "experiment_id": run_summary["experiment_id"],
        "split_mode": run_summary["split_mode"],
        "num_features": run_summary["num_features"],
        "selected_config": cfg["config_id"],
        "C": cfg["C"],
        "class_weight": str(cfg["class_weight"]),
        "train_rows": run_summary["partitions"]["train"]["rows"],
        "val_rows": run_summary["partitions"]["val"]["rows"],
        "test_rows": run_summary["partitions"]["test"]["rows"],
        "val_pr_auc": vm["pr_auc"],
        "val_roc_auc": vm["roc_auc"],
        "val_brier": vm["brier_score"],
        "test_pr_auc": tm["pr_auc"],
        "test_roc_auc": tm["roc_auc"],
        "test_brier": tm["brier_score"],
        "tau_f1": th["tau_f1"]["threshold"],
        "test_f1_precision": tm_f1["precision"],
        "test_f1_recall": tm_f1["recall"],
        "test_f1_specificity": tm_f1["specificity"],
        "test_f1_score": tm_f1["f1"],
        "test_f1_bal_acc": tm_f1["balanced_accuracy"],
        "tau_screen": th["tau_screen"]["threshold"],
        "screen_feasible": th["tau_screen"]["feasible_recall_target"],
        "test_scr_precision": tm_scr["precision"],
        "test_scr_recall": tm_scr["recall"],
        "test_scr_specificity": tm_scr["specificity"],
        "test_scr_f1": tm_scr["f1"],
        "test_scr_bal_acc": tm_scr["balanced_accuracy"],
        "test_ref050_f1": tm_ref["f1"],
        "test_ref050_recall": tm_ref["recall"],
        "test_ref050_specificity": tm_ref["specificity"],
        "runtime_sec": run_summary["execution_time_sec"]["total_experiment"],
    }


def run_all_lr_experiments(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR,
    raw_path: Path = DEFAULT_RAW_DATA_PATH,
    verify_raw_sha256: bool = True,
) -> dict[str, Any]:
    """Execute all 19 approved Logistic Regression experiments (10 primary, 6 sens, 3 dedup)."""
    raw_sha = compute_file_sha256(raw_path)
    if verify_raw_sha256 and raw_sha != EXPECTED_RAW_SHA256:
        raise ValueError(f"Raw CSV SHA-256 mismatch: {raw_sha} != {EXPECTED_RAW_SHA256}")

    run_plan: list[tuple[str, Literal["primary", "sensitivity", "dedup"]]] = [
        *[(exp, "primary") for exp in PRIMARY_EXPERIMENTS],
        *[(exp, "sensitivity") for exp in OWN_SIG_SENSITIVITY_EXPERIMENTS],
        *[(exp, "dedup") for exp in DEDUP_EXPERIMENTS],
    ]

    all_summaries: list[dict[str, Any]] = []
    all_val_config_rows: list[dict[str, Any]] = []

    for exp_id, mode in run_plan:
        print(f"Running Logistic Regression: mode={mode}, experiment={exp_id}...")
        summary = run_single_lr_experiment(
            experiment_id=exp_id,
            mode=mode,
            processed_dir=processed_dir,
            artifacts_dir=artifacts_dir,
        )
        all_summaries.append(summary)

        val_cfgs = json.loads(
            (artifacts_dir / mode / exp_id / "validation_configs.json").read_text(encoding="utf-8")
        )
        for item in val_cfgs:
            all_val_config_rows.append({
                "experiment_id": exp_id,
                "split_mode": mode,
                "config_id": item["config_id"],
                "C": item["config"]["C"],
                "class_weight": str(item["config"]["class_weight"]),
                "val_pr_auc": item["val_ranking"]["pr_auc"],
                "val_roc_auc": item["val_ranking"]["roc_auc"],
                "val_brier": item["val_ranking"]["brier_score"],
                "fit_and_val_sec": item["fit_and_val_sec"],
            })

    summary_dir = artifacts_dir / "summary"
    summary_dir.mkdir(parents=True, exist_ok=True)

    flat_df = pd.DataFrame([_flatten_summary_row(s) for s in all_summaries])
    flat_df.loc[flat_df["split_mode"] == "primary"].to_csv(
        summary_dir / "primary_summary.csv", index=False
    )
    flat_df.loc[flat_df["split_mode"] == "sensitivity"].to_csv(
        summary_dir / "sensitivity_summary.csv", index=False
    )
    flat_df.loc[flat_df["split_mode"] == "dedup"].to_csv(
        summary_dir / "dedup_summary.csv", index=False
    )
    pd.DataFrame(all_val_config_rows).to_csv(
        summary_dir / "all_validation_configs.csv", index=False
    )

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_family": MODEL_FAMILY,
        "random_seed": RANDOM_SEED,
        "raw_csv_sha256": raw_sha,
        "environment": get_runtime_environment_metadata(),
        "total_experiments": len(all_summaries),
        "counts_by_mode": {
            "primary": len(PRIMARY_EXPERIMENTS),
            "sensitivity": len(OWN_SIG_SENSITIVITY_EXPERIMENTS),
            "dedup": len(DEDUP_EXPERIMENTS),
        },
        "approved_configs": [asdict(c) for c in APPROVED_LR_CONFIGS],
        "experiments": all_summaries,
    }
    (summary_dir / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for Phase 3 Step 2 Logistic Regression runner."""
    parser = argparse.ArgumentParser(
        description="Run Phase 3 Step 2 Logistic Regression baseline across approved experiments."
    )
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--skip-raw-sha256", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    manifest = run_all_lr_experiments(
        processed_dir=args.processed_dir,
        artifacts_dir=args.artifacts_dir,
        verify_raw_sha256=not args.skip_raw_sha256,
    )
    print(f"Completed {manifest['total_experiments']} Logistic Regression experiments.")
    print(f"Artifacts written to: {args.artifacts_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
