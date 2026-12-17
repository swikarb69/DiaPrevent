"""Phase 3, Step 5: Paired model comparison and statistical hypothesis testing.

Implements the exact pre-specified confirmatory and sensitivity statistical testing
protocol from ``reports/phase3_modeling_protocol.md`` (Section 9) over saved
Phase 3 test predictions without retraining models or modifying saved artifacts:

- Stratified paired bootstrap resampling (B = 1,000, seed = 42) on identical test rows
- 24 primary confirmatory contrasts (15 feature-group + 9 model-family) with
  Holm-Bonferroni correction separately for PR-AUC (primary, m = 24) and ROC-AUC (secondary, m = 24)
- Paired McNemar tests (exact binomial when discordant < 25, else continuity-corrected chi2)
  with Holm-Bonferroni correction within threshold (m = 24) and across both thresholds (m = 48)
- Secondary paired sensitivity family on primary split (m_3 = 18)
- Exploratory within-dedup_c paired contrasts (m_dedup = 9)
- Independent stratified bootstrap CIs for A0, B0, own-signature sensitivity, and dedup tracks
- Publication-quality comparison & calibration figures from saved predictions
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
from scipy.stats import binomtest, chi2
from sklearn.calibration import calibration_curve
from sklearn.metrics import average_precision_score, roc_auc_score

from src.data.feature_groups import DEDUP_ROW_ID_COL, EXPERIMENTS, RANDOM_SEED, ROW_ID_COL, SOURCE_ROW_ID_COL
from src.data.validation import compute_file_sha256

MODEL_FAMILIES: tuple[str, ...] = ("logistic_regression", "random_forest", "xgboost")
MODEL_DISPLAY_NAMES: dict[str, str] = {
    "logistic_regression": "Logistic Regression",
    "random_forest": "Random Forest",
    "xgboost": "XGBoost",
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
SENSITIVITY_EXPERIMENTS: tuple[str, ...] = ("A", "B", "B-S1", "C-S1", "B-S2", "C-S2")
DEDUP_EXPERIMENTS: tuple[str, ...] = ("A", "B", "C")

PRIMARY_FEATURE_CONTRASTS: tuple[tuple[str, str], ...] = (
    ("C", "B"),
    ("C", "A"),
    ("B", "A"),
    ("A", "D0"),
    ("B", "D0"),
)
MODEL_FAMILY_CONTRASTS: tuple[tuple[str, str], ...] = (
    ("random_forest", "logistic_regression"),
    ("xgboost", "logistic_regression"),
    ("xgboost", "random_forest"),
)
MODEL_FAMILY_CONTRAST_EXPERIMENTS: tuple[str, ...] = ("A", "B", "C")

SECONDARY_SENSITIVITY_CONTRASTS: tuple[tuple[str, str], ...] = (
    ("C-S1", "B-S1"),
    ("C-S2", "B-S2"),
    ("C", "C-S1"),
    ("C", "C-S2"),
    ("B", "B-S1"),
    ("B", "B-S2"),
)
DEDUP_EXPLORATORY_CONTRASTS: tuple[tuple[str, str], ...] = (
    ("C", "B"),
    ("C", "A"),
    ("B", "A"),
)

DEFAULT_PHASE3_ARTIFACTS_DIR = Path(__file__).resolve().parents[2] / "artifacts" / "phase3"
DEFAULT_PROCESSED_DIR = Path(__file__).resolve().parents[2] / "data" / "processed"
DEFAULT_OUTPUT_DIR = DEFAULT_PHASE3_ARTIFACTS_DIR / "model_comparison"
DEFAULT_BOOTSTRAP_B = 1000
EXPECTED_PRIMARY_TEST_ROWS = 37_867
EXPECTED_PRIMARY_NEG = 32_576
EXPECTED_PRIMARY_POS = 5_291
EXPECTED_DEDUP_TEST_ROWS = 34_416
EXPECTED_DEDUP_NEG = 29_154
EXPECTED_DEDUP_POS = 5_262


@dataclass(frozen=True)
class LoadedRunRecord:
    """Verified saved artifacts for one (model_family, split_mode, experiment_id) run."""

    model_family: str
    split_mode: str
    experiment_id: str
    run_summary: dict[str, Any]
    predictions_df: pd.DataFrame
    y_true: np.ndarray
    y_prob: np.ndarray
    y_pred_tau_f1: np.ndarray
    y_pred_tau_screen: np.ndarray
    predictions_sha256: str
    summary_sha256: str


@dataclass(frozen=True)
class PairedContrastSpec:
    """Specification for one paired statistical hypothesis test on identical test rows."""

    contrast_id: str
    family_group: str
    comparison_label: str
    model_a: str
    exp_a: str
    model_b: str
    exp_b: str


def _sha256_int_array(arr: np.ndarray) -> str:
    """Compute a deterministic SHA-256 digest of a 1-D integer array."""
    return hashlib.sha256(np.ascontiguousarray(arr, dtype=np.int64).tobytes()).hexdigest()


def generate_stratified_bootstrap_indices(
    y_true: np.ndarray,
    n_bootstrap: int = DEFAULT_BOOTSTRAP_B,
    seed: int = RANDOM_SEED,
) -> tuple[np.ndarray, np.ndarray]:
    """Generate stratified paired bootstrap replicate sample-weight matrix.

    Separately resamples negative (class 0) and positive (class 1) indices with
    replacement using ``np.random.default_rng(seed)``, preserving exact class counts
    per replicate. Returns ``(weights_matrix, sampled_indices_digest)`` where
    ``weights_matrix`` has shape ``(n_bootstrap, len(y_true))``.
    """
    yt = np.asarray(y_true, dtype=np.int64)
    if yt.ndim != 1 or len(yt) == 0:
        raise ValueError("y_true must be a non-empty 1-D binary array.")
    if n_bootstrap <= 0:
        raise ValueError(f"n_bootstrap must be positive; got {n_bootstrap}.")

    neg_idx = np.flatnonzero(yt == 0)
    pos_idx = np.flatnonzero(yt == 1)
    n_neg, n_pos = len(neg_idx), len(pos_idx)
    if n_neg == 0 or n_pos == 0:
        raise ValueError("Stratified bootstrap requires both class 0 and class 1 observations.")

    rng = np.random.default_rng(seed)
    n_total = len(yt)
    weights = np.empty((n_bootstrap, n_total), dtype=np.float64)
    digest_hasher = hashlib.sha256()

    for b in range(n_bootstrap):
        draw_neg = neg_idx[rng.integers(0, n_neg, size=n_neg)]
        draw_pos = pos_idx[rng.integers(0, n_pos, size=n_pos)]
        sampled = np.concatenate([draw_neg, draw_pos])
        weights[b] = np.bincount(sampled, minlength=n_total).astype(np.float64)
        digest_hasher.update(sampled.tobytes())

    return weights, digest_hasher.hexdigest()


def compute_bootstrap_metric_replicates(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    weights_matrix: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute exact PR-AUC (Average Precision) and ROC-AUC for every replicate.

    Pre-sorts ``y_prob`` descending once per model and evaluates cumulative weighted
    TP/FP counts across distinct score thresholds, matching scikit-learn's
    ``average_precision_score`` and ``roc_auc_score`` to machine epsilon (< 1e-15).
    """
    yt = np.asarray(y_true, dtype=np.int64)
    yp = np.asarray(y_prob, dtype=np.float64)
    if len(yt) != len(yp) or weights_matrix.shape[1] != len(yt):
        raise ValueError("Shape mismatch between y_true, y_prob, and weights_matrix.")

    desc_order = np.argsort(yp, kind="mergesort")[::-1]
    yt_sorted = yt[desc_order].astype(np.float64)
    yp_sorted = yp[desc_order]
    distinct_idxs = np.where(np.diff(yp_sorted))[0]
    thr_idxs = np.r_[distinct_idxs, len(yp_sorted) - 1]

    n_boot = weights_matrix.shape[0]
    pr_reps = np.empty(n_boot, dtype=np.float64)
    roc_reps = np.empty(n_boot, dtype=np.float64)
    neg_sorted = 1.0 - yt_sorted

    for b in range(n_boot):
        w_s = weights_matrix[b, desc_order]
        tps = np.cumsum(yt_sorted * w_s)[thr_idxs]
        fps = np.cumsum(neg_sorted * w_s)[thr_idxs]
        tot = tps + fps
        mask = np.r_[True, np.diff(tot) > 0.0]
        if tot[0] == 0.0:
            mask[0] = False

        tps_u = tps[mask]
        fps_u = fps[mask]
        tot_u = tot[mask]

        precision = tps_u / tot_u
        recall = np.r_[0.0, tps_u / tps_u[-1]]
        pr_reps[b] = float(np.sum(np.diff(recall) * precision))

        tpr = recall
        fpr = np.r_[0.0, fps_u / fps_u[-1]]
        roc_reps[b] = float(np.trapezoid(tpr, fpr))

    return pr_reps, roc_reps


def summarize_bootstrap_ci(
    point_estimate: float,
    replicates: np.ndarray,
    alpha: float = 0.05,
) -> dict[str, float]:
    """Summarize point estimate and two-sided percentile bootstrap CI."""
    low_q = 100.0 * (alpha / 2.0)
    high_q = 100.0 * (1.0 - alpha / 2.0)
    ci_low, ci_high = np.percentile(replicates, [low_q, high_q])
    return {
        "point": float(point_estimate),
        "ci_lower": float(ci_low),
        "ci_upper": float(ci_high),
        "bootstrap_mean": float(np.mean(replicates)),
        "bootstrap_sd": float(np.std(replicates, ddof=1)),
    }


def evaluate_paired_bootstrap_delta(
    point_a: float,
    point_b: float,
    reps_a: np.ndarray,
    reps_b: np.ndarray,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Evaluate paired difference (A - B) using identical bootstrap replicate scores.

    Follows Section 9 of ``reports/phase3_modeling_protocol.md``:
    - 95% percentile bootstrap CI on ``Delta = score_A - score_B``
    - Two-sided p-value: ``max(min(2 * min(P(Delta <= 0), P(Delta >= 0)), 1.0), 1 / (B + 1))``
    """
    if reps_a.shape != reps_b.shape or reps_a.ndim != 1:
        raise ValueError("Paired bootstrap replicates must have identical 1-D shapes.")

    n_boot = len(reps_a)
    deltas = reps_a - reps_b
    point_diff = float(point_a - point_b)
    ci_low, ci_high = np.percentile(deltas, [100.0 * (alpha / 2.0), 100.0 * (1.0 - alpha / 2.0)])

    p_le = float(np.mean(deltas <= 0.0))
    p_ge = float(np.mean(deltas >= 0.0))
    p_raw = max(min(2.0 * min(p_le, p_ge), 1.0), 1.0 / (n_boot + 1))

    if point_diff > 0.0:
        direction = "A > B"
    elif point_diff < 0.0:
        direction = "A < B"
    else:
        direction = "Equal"

    return {
        "metric_a": float(point_a),
        "metric_b": float(point_b),
        "point_diff": point_diff,
        "ci_lower": float(ci_low),
        "ci_upper": float(ci_high),
        "bootstrap_sd": float(np.std(deltas, ddof=1)),
        "p_raw": float(p_raw),
        "n_bootstrap": int(n_boot),
        "direction": direction,
    }


def apply_holm_bonferroni(p_values: Sequence[float]) -> np.ndarray:
    """Apply exact step-down Holm-Bonferroni multiplicity correction."""
    p_arr = np.asarray(p_values, dtype=np.float64)
    if p_arr.ndim != 1:
        raise ValueError("p_values must be 1-dimensional.")
    m = len(p_arr)
    if m == 0:
        return np.array([], dtype=np.float64)
    if np.any((p_arr < 0.0) | (p_arr > 1.0) | ~np.isfinite(p_arr)):
        raise ValueError("All p-values must be finite numbers within [0.0, 1.0].")

    order = np.argsort(p_arr, kind="mergesort")
    sorted_p = p_arr[order]
    multipliers = np.arange(m, 0, -1, dtype=np.float64)
    scaled = sorted_p * multipliers
    stepdown = np.minimum(1.0, np.maximum.accumulate(scaled))

    adjusted = np.empty(m, dtype=np.float64)
    adjusted[order] = stepdown
    return adjusted


def compute_mcnemar_test(
    y_true: np.ndarray,
    y_pred_a: np.ndarray,
    y_pred_b: np.ndarray,
) -> dict[str, Any]:
    """Perform paired McNemar correctness disagreement test between binary predictions.

    Constructs the 2x2 paired correctness table relative to ``y_true``:
    - ``n10``: Model A correct and Model B wrong
    - ``n01``: Model A wrong and Model B correct
    Uses exact two-sided binomial test when ``n10 + n01 < 25`` and continuity-corrected
    chi-square test ``(|n10 - n01| - 1)^2 / (n10 + n01)`` otherwise (Protocol Section 9).
    """
    yt = np.asarray(y_true, dtype=np.int64)
    pa = np.asarray(y_pred_a, dtype=np.int64)
    pb = np.asarray(y_pred_b, dtype=np.int64)
    if not (yt.shape == pa.shape == pb.shape and yt.ndim == 1):
        raise ValueError("y_true, y_pred_a, and y_pred_b must have identical 1-D shapes.")

    correct_a = pa == yt
    correct_b = pb == yt

    n11 = int(np.sum(correct_a & correct_b))
    n10 = int(np.sum(correct_a & ~correct_b))
    n01 = int(np.sum(~correct_a & correct_b))
    n00 = int(np.sum(~correct_a & ~correct_b))
    n_disc = n10 + n01

    acc_a = float(np.mean(correct_a))
    acc_b = float(np.mean(correct_b))

    if n_disc < 25:
        method = "exact_binomial"
        if n_disc == 0:
            statistic = 0.0
            p_raw = 1.0
        else:
            minor = min(n10, n01)
            statistic = float(minor)
            p_raw = float(binomtest(minor, n=n_disc, p=0.5, alternative="two-sided").pvalue)
    else:
        method = "chi2_continuity_corrected"
        numerator = max(0.0, abs(n10 - n01) - 1.0)
        statistic = float((numerator ** 2) / n_disc)
        p_raw = float(chi2.sf(statistic, df=1))

    return {
        "n_both_correct": n11,
        "n10_a_correct_b_wrong": n10,
        "n01_a_wrong_b_correct": n01,
        "n_both_wrong": n00,
        "total_discordant": n_disc,
        "accuracy_a": acc_a,
        "accuracy_b": acc_b,
        "accuracy_diff": float(acc_a - acc_b),
        "method": method,
        "statistic": statistic,
        "p_raw": p_raw,
    }


def load_and_verify_saved_runs(
    artifacts_dir: Path = DEFAULT_PHASE3_ARTIFACTS_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> tuple[dict[tuple[str, str, str], LoadedRunRecord], dict[str, Any]]:
    """Load all 57 saved Phase 3 runs (3 models x 19 experiments) and verify alignment.

    Never retrains models or alters any saved prediction or manifest file.
    """
    plan: list[tuple[str, str]] = [
        *[("primary", e) for e in PRIMARY_EXPERIMENTS],
        *[("sensitivity", e) for e in SENSITIVITY_EXPERIMENTS],
        *[("dedup", e) for e in DEDUP_EXPERIMENTS],
    ]

    records: dict[tuple[str, str, str], LoadedRunRecord] = {}
    manifest_hashes: dict[str, str] = {}
    prediction_hashes: dict[str, str] = {}

    for family in MODEL_FAMILIES:
        manifest_path = artifacts_dir / family / "summary" / "run_manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"Missing run manifest for '{family}': {manifest_path}")
        manifest_hashes[family] = compute_file_sha256(manifest_path)

        for mode, exp_id in plan:
            exp_dir = artifacts_dir / family / mode / exp_id
            sum_path = exp_dir / "run_summary.json"
            pred_path = exp_dir / "test_predictions.csv"
            run_sum = json.loads(sum_path.read_text(encoding="utf-8"))
            preds = pd.read_csv(pred_path)

            yt = preds["y_true"].to_numpy(dtype=np.int64)
            yp = preds["y_prob"].to_numpy(dtype=np.float64)
            if not np.all(np.isfinite(yp)) or np.any((yp < 0.0) | (yp > 1.0)):
                raise ValueError(f"Invalid probabilities in {pred_path}")
            if not set(np.unique(yt).tolist()).issubset({0, 1}):
                raise ValueError(f"Invalid targets in {pred_path}")

            y_pred_f1 = preds["y_pred_tau_f1"].to_numpy(dtype=np.int64)
            y_pred_scr = preds["y_pred_tau_screen"].to_numpy(dtype=np.int64)
            tau_f1 = float(run_sum["threshold_selection"]["tau_f1"]["threshold"])
            tau_scr = float(run_sum["threshold_selection"]["tau_screen"]["threshold"])
            if not np.array_equal((yp >= tau_f1).astype(np.int64), y_pred_f1):
                raise AssertionError(f"y_pred_tau_f1 threshold mismatch in {pred_path}")
            if not np.array_equal((yp >= tau_scr).astype(np.int64), y_pred_scr):
                raise AssertionError(f"y_pred_tau_screen threshold mismatch in {pred_path}")

            # Verify point metrics match saved run_summary test_metrics
            ap_check = float(average_precision_score(yt, yp, pos_label=1))
            roc_check = float(roc_auc_score(yt, yp))
            if abs(ap_check - float(run_sum["test_metrics"]["pr_auc"])) > 1e-12:
                raise AssertionError(f"PR-AUC mismatch vs run_summary in {pred_path}")
            if abs(roc_check - float(run_sum["test_metrics"]["roc_auc"])) > 1e-12:
                raise AssertionError(f"ROC-AUC mismatch vs run_summary in {pred_path}")

            pred_sha = compute_file_sha256(pred_path)
            sum_sha = compute_file_sha256(sum_path)
            prediction_hashes[f"{family}/{mode}/{exp_id}"] = pred_sha

            records[(family, mode, exp_id)] = LoadedRunRecord(
                model_family=family,
                split_mode=mode,
                experiment_id=exp_id,
                run_summary=run_sum,
                predictions_df=preds,
                y_true=yt,
                y_prob=yp,
                y_pred_tau_f1=y_pred_f1,
                y_pred_tau_screen=y_pred_scr,
                predictions_sha256=pred_sha,
                summary_sha256=sum_sha,
            )

    # Strict primary identity alignment across all 30 primary prediction files
    prim_ref_ids: np.ndarray | None = None
    prim_ref_y: np.ndarray | None = None
    for family in MODEL_FAMILIES:
        for exp_id in PRIMARY_EXPERIMENTS:
            rec = records[(family, "primary", exp_id)]
            row_ids = rec.predictions_df[ROW_ID_COL].to_numpy(dtype=np.int64)
            if len(row_ids) != EXPECTED_PRIMARY_TEST_ROWS:
                raise AssertionError(f"Expected {EXPECTED_PRIMARY_TEST_ROWS} primary rows; got {len(row_ids)}")
            if prim_ref_ids is None:
                prim_ref_ids = row_ids
                prim_ref_y = rec.y_true
                n_pos = int(prim_ref_y.sum())
                n_neg = int(len(prim_ref_y) - n_pos)
                if n_neg != EXPECTED_PRIMARY_NEG or n_pos != EXPECTED_PRIMARY_POS:
                    raise AssertionError(f"Unexpected primary counts: neg={n_neg}, pos={n_pos}")
            else:
                if not np.array_equal(row_ids, prim_ref_ids):
                    raise AssertionError(f"Primary row_id order mismatch for {family}/{exp_id}")
                if not np.array_equal(rec.y_true, prim_ref_y):
                    raise AssertionError(f"Primary y_true mismatch for {family}/{exp_id}")

    # Strict dedup identity alignment across all 9 dedup prediction files
    dedup_ref_ids: np.ndarray | None = None
    dedup_ref_src: np.ndarray | None = None
    dedup_ref_y: np.ndarray | None = None
    for family in MODEL_FAMILIES:
        for exp_id in DEDUP_EXPERIMENTS:
            rec = records[(family, "dedup", exp_id)]
            d_ids = rec.predictions_df[DEDUP_ROW_ID_COL].to_numpy(dtype=np.int64)
            s_ids = rec.predictions_df[SOURCE_ROW_ID_COL].to_numpy(dtype=np.int64)
            if len(d_ids) != EXPECTED_DEDUP_TEST_ROWS:
                raise AssertionError(f"Expected {EXPECTED_DEDUP_TEST_ROWS} dedup rows; got {len(d_ids)}")
            if dedup_ref_ids is None:
                dedup_ref_ids = d_ids
                dedup_ref_src = s_ids
                dedup_ref_y = rec.y_true
                n_pos = int(dedup_ref_y.sum())
                n_neg = int(len(dedup_ref_y) - n_pos)
                if n_neg != EXPECTED_DEDUP_NEG or n_pos != EXPECTED_DEDUP_POS:
                    raise AssertionError(f"Unexpected dedup counts: neg={n_neg}, pos={n_pos}")
            else:
                if not np.array_equal(d_ids, dedup_ref_ids) or not np.array_equal(s_ids, dedup_ref_src):
                    raise AssertionError(f"Dedup row ID mismatch for {family}/{exp_id}")
                if not np.array_equal(rec.y_true, dedup_ref_y):
                    raise AssertionError(f"Dedup y_true mismatch for {family}/{exp_id}")

    # Sensitivity split independent manifest alignment
    sens_manifest_path = processed_dir / "manifests" / "sensitivity_splits.csv"
    sens_manifest_sha = compute_file_sha256(sens_manifest_path)
    sens_df = pd.read_csv(sens_manifest_path)
    sens_row_counts: dict[str, int] = {}
    for exp_id in SENSITIVITY_EXPERIMENTS:
        col = EXPERIMENTS[exp_id].manifest_column
        assert col is not None
        expected_ids = sens_df.loc[sens_df[col] == "test", ROW_ID_COL].to_numpy(dtype=np.int64)
        sens_row_counts[exp_id] = int(len(expected_ids))
        for family in MODEL_FAMILIES:
            rec = records[(family, "sensitivity", exp_id)]
            actual_ids = rec.predictions_df[ROW_ID_COL].to_numpy(dtype=np.int64)
            if not np.array_equal(actual_ids, expected_ids):
                raise AssertionError(f"Sensitivity row_id alignment mismatch for {family}/{exp_id}")

    alignment_manifest = {
        "verified_runs": len(records),
        "primary_test_rows": EXPECTED_PRIMARY_TEST_ROWS,
        "primary_negative_count": EXPECTED_PRIMARY_NEG,
        "primary_positive_count": EXPECTED_PRIMARY_POS,
        "primary_row_id_sha256": _sha256_int_array(prim_ref_ids),
        "primary_y_true_sha256": _sha256_int_array(prim_ref_y),
        "dedup_test_rows": EXPECTED_DEDUP_TEST_ROWS,
        "dedup_negative_count": EXPECTED_DEDUP_NEG,
        "dedup_positive_count": EXPECTED_DEDUP_POS,
        "dedup_row_id_sha256": _sha256_int_array(dedup_ref_ids),
        "dedup_source_row_id_sha256": _sha256_int_array(dedup_ref_src),
        "dedup_y_true_sha256": _sha256_int_array(dedup_ref_y),
        "sensitivity_test_rows": sens_row_counts,
        "sensitivity_splits_manifest_sha256": sens_manifest_sha,
        "model_manifest_sha256": manifest_hashes,
        "prediction_file_sha256": prediction_hashes,
    }
    return records, alignment_manifest


def build_primary_confirmatory_specs() -> list[PairedContrastSpec]:
    """Return exact m = 24 pre-specified primary confirmatory paired contrasts."""
    specs: list[PairedContrastSpec] = []
    # Family 1: 15 primary feature-group contrasts (5 pairs x 3 model families)
    for exp_a, exp_b in PRIMARY_FEATURE_CONTRASTS:
        for fam in MODEL_FAMILIES:
            specs.append(
                PairedContrastSpec(
                    contrast_id=f"{fam}:{exp_a}_vs_{exp_b}",
                    family_group="feature_group",
                    comparison_label=f"{MODEL_DISPLAY_NAMES[fam]}: {exp_a} vs {exp_b}",
                    model_a=fam,
                    exp_a=exp_a,
                    model_b=fam,
                    exp_b=exp_b,
                )
            )
    # Family 2: 9 primary model-family contrasts (3 model pairs x 3 experiments A, B, C)
    for mod_a, mod_b in MODEL_FAMILY_CONTRASTS:
        for exp_id in MODEL_FAMILY_CONTRAST_EXPERIMENTS:
            specs.append(
                PairedContrastSpec(
                    contrast_id=f"{exp_id}:{mod_a}_vs_{mod_b}",
                    family_group="model_family",
                    comparison_label=f"{exp_id}: {MODEL_DISPLAY_NAMES[mod_a]} vs {MODEL_DISPLAY_NAMES[mod_b]}",
                    model_a=mod_a,
                    exp_a=exp_id,
                    model_b=mod_b,
                    exp_b=exp_id,
                )
            )
    assert len(specs) == 24
    return specs


def build_secondary_sensitivity_specs() -> list[PairedContrastSpec]:
    """Return exact m_3 = 18 secondary paired sensitivity contrasts on mode='primary'."""
    specs: list[PairedContrastSpec] = []
    for exp_a, exp_b in SECONDARY_SENSITIVITY_CONTRASTS:
        for fam in MODEL_FAMILIES:
            specs.append(
                PairedContrastSpec(
                    contrast_id=f"sec_sens:{fam}:{exp_a}_vs_{exp_b}",
                    family_group="secondary_sensitivity",
                    comparison_label=f"{MODEL_DISPLAY_NAMES[fam]}: {exp_a} vs {exp_b}",
                    model_a=fam,
                    exp_a=exp_a,
                    model_b=fam,
                    exp_b=exp_b,
                )
            )
    assert len(specs) == 18
    return specs


def build_dedup_exploratory_specs() -> list[PairedContrastSpec]:
    """Return exact m_dedup = 9 exploratory paired contrasts within dedup_c."""
    specs: list[PairedContrastSpec] = []
    for exp_a, exp_b in DEDUP_EXPLORATORY_CONTRASTS:
        for fam in MODEL_FAMILIES:
            specs.append(
                PairedContrastSpec(
                    contrast_id=f"dedup:{fam}:{exp_a}_vs_{exp_b}",
                    family_group="dedup_exploratory",
                    comparison_label=f"{MODEL_DISPLAY_NAMES[fam]} (dedup): {exp_a} vs {exp_b}",
                    model_a=fam,
                    exp_a=exp_a,
                    model_b=fam,
                    exp_b=exp_b,
                )
            )
    assert len(specs) == 9
    return specs


def _evaluate_paired_family(
    specs: list[PairedContrastSpec],
    mode: Literal["primary", "dedup"],
    records: dict[tuple[str, str, str], LoadedRunRecord],
    boot_cache: dict[tuple[str, str, str], tuple[np.ndarray, np.ndarray]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Evaluate paired bootstrap PR-AUC/ROC-AUC and paired McNemar for one hypothesis family."""
    boot_rows: list[dict[str, Any]] = []
    mcnemar_rows: list[dict[str, Any]] = []

    for spec in specs:
        rec_a = records[(spec.model_a, mode, spec.exp_a)]
        rec_b = records[(spec.model_b, mode, spec.exp_b)]
        pr_reps_a, roc_reps_a = boot_cache[(spec.model_a, mode, spec.exp_a)]
        pr_reps_b, roc_reps_b = boot_cache[(spec.model_b, mode, spec.exp_b)]

        tm_a = rec_a.run_summary["test_metrics"]
        tm_b = rec_b.run_summary["test_metrics"]

        pr_res = evaluate_paired_bootstrap_delta(tm_a["pr_auc"], tm_b["pr_auc"], pr_reps_a, pr_reps_b)
        roc_res = evaluate_paired_bootstrap_delta(tm_a["roc_auc"], tm_b["roc_auc"], roc_reps_a, roc_reps_b)

        boot_rows.append({
            "contrast_id": spec.contrast_id,
            "family_group": spec.family_group,
            "comparison": spec.comparison_label,
            "split_mode": mode,
            "model_a": spec.model_a,
            "exp_a": spec.exp_a,
            "model_b": spec.model_b,
            "exp_b": spec.exp_b,
            "n_bootstrap": pr_res["n_bootstrap"],
            "pr_auc_a": pr_res["metric_a"],
            "pr_auc_b": pr_res["metric_b"],
            "delta_pr_auc": pr_res["point_diff"],
            "pr_ci_lower": pr_res["ci_lower"],
            "pr_ci_upper": pr_res["ci_upper"],
            "pr_p_raw": pr_res["p_raw"],
            "pr_direction": pr_res["direction"],
            "roc_auc_a": roc_res["metric_a"],
            "roc_auc_b": roc_res["metric_b"],
            "delta_roc_auc": roc_res["point_diff"],
            "roc_ci_lower": roc_res["ci_lower"],
            "roc_ci_upper": roc_res["ci_upper"],
            "roc_p_raw": roc_res["p_raw"],
            "roc_direction": roc_res["direction"],
        })

        for policy, pred_a, pred_b in (
            ("tau_f1", rec_a.y_pred_tau_f1, rec_b.y_pred_tau_f1),
            ("tau_screen", rec_a.y_pred_tau_screen, rec_b.y_pred_tau_screen),
        ):
            mc = compute_mcnemar_test(rec_a.y_true, pred_a, pred_b)
            mcnemar_rows.append({
                "contrast_id": spec.contrast_id,
                "family_group": spec.family_group,
                "comparison": spec.comparison_label,
                "split_mode": mode,
                "threshold_policy": policy,
                "model_a": spec.model_a,
                "exp_a": spec.exp_a,
                "model_b": spec.model_b,
                "exp_b": spec.exp_b,
                **mc,
            })

    boot_df = pd.DataFrame(boot_rows)
    boot_df["pr_p_holm"] = apply_holm_bonferroni(boot_df["pr_p_raw"].to_numpy())
    boot_df["pr_significant_holm_05"] = boot_df["pr_p_holm"] < 0.05
    boot_df["roc_p_holm"] = apply_holm_bonferroni(boot_df["roc_p_raw"].to_numpy())
    boot_df["roc_significant_holm_05"] = boot_df["roc_p_holm"] < 0.05

    mcnemar_df = pd.DataFrame(mcnemar_rows)
    mcnemar_df["p_holm_within_threshold"] = np.nan
    for policy in ("tau_f1", "tau_screen"):
        mask = mcnemar_df["threshold_policy"] == policy
        mcnemar_df.loc[mask, "p_holm_within_threshold"] = apply_holm_bonferroni(
            mcnemar_df.loc[mask, "p_raw"].to_numpy()
        )
    mcnemar_df["significant_within_holm_05"] = mcnemar_df["p_holm_within_threshold"] < 0.05
    mcnemar_df["p_holm_combined_thresholds"] = apply_holm_bonferroni(mcnemar_df["p_raw"].to_numpy())
    mcnemar_df["significant_combined_holm_05"] = mcnemar_df["p_holm_combined_thresholds"] < 0.05
    return boot_df, mcnemar_df


def _build_descriptive_tables(
    records: dict[tuple[str, str, str], LoadedRunRecord],
    prim_boot_cache: dict[tuple[str, str, str], tuple[np.ndarray, np.ndarray]],
    dedup_boot_cache: dict[tuple[str, str, str], tuple[np.ndarray, np.ndarray]],
    n_bootstrap: int,
    seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build primary summary, validation selection summary, sensitivity CI, and dedup CI tables."""
    primary_rows: list[dict[str, Any]] = []
    val_rows: list[dict[str, Any]] = []

    for exp_id in PRIMARY_EXPERIMENTS:
        for fam in MODEL_FAMILIES:
            rec = records[(fam, "primary", exp_id)]
            rs = rec.run_summary
            vm = rs["val_metrics"]
            tm = rs["test_metrics"]
            th = rs["threshold_selection"]
            pr_reps, roc_reps = prim_boot_cache[(fam, "primary", exp_id)]
            pr_ci = summarize_bootstrap_ci(tm["pr_auc"], pr_reps)
            roc_ci = summarize_bootstrap_ci(tm["roc_auc"], roc_reps)

            tm_f1 = tm["thresholded"]["tau_f1"]
            tm_scr = tm["thresholded"]["tau_screen"]
            tm_ref = tm["thresholded"]["ref_0.50"]

            val_rows.append({
                "experiment_id": exp_id,
                "model_family": fam,
                "selected_config": rs["selected_configuration"]["config_id"],
                "val_pr_auc": vm["pr_auc"],
                "val_roc_auc": vm["roc_auc"],
                "val_brier": vm["brier_score"],
                "tau_f1": th["tau_f1"]["threshold"],
                "val_f1_score": th["tau_f1"]["val_f1"],
                "tau_screen": th["tau_screen"]["threshold"],
                "val_scr_recall": th["tau_screen"]["val_recall"],
                "val_scr_specificity": th["tau_screen"]["val_specificity"],
                "screen_feasible": th["tau_screen"]["feasible_recall_target"],
            })

            primary_rows.append({
                "experiment_id": exp_id,
                "model_family": fam,
                "num_features": rs["num_features"],
                "selected_config": rs["selected_configuration"]["config_id"],
                "val_pr_auc": vm["pr_auc"],
                "test_pr_auc": pr_ci["point"],
                "pr_ci_lower": pr_ci["ci_lower"],
                "pr_ci_upper": pr_ci["ci_upper"],
                "test_roc_auc": roc_ci["point"],
                "roc_ci_lower": roc_ci["ci_lower"],
                "roc_ci_upper": roc_ci["ci_upper"],
                "test_brier": tm["brier_score"],
                "tau_f1": th["tau_f1"]["threshold"],
                "f1_precision": tm_f1["precision"],
                "f1_recall": tm_f1["recall"],
                "f1_specificity": tm_f1["specificity"],
                "f1_score": tm_f1["f1"],
                "f1_bal_acc": tm_f1["balanced_accuracy"],
                "f1_cm": json.dumps(tm_f1["confusion_matrix"]),
                "tau_screen": th["tau_screen"]["threshold"],
                "scr_feasible_val": th["tau_screen"]["feasible_recall_target"],
                "scr_precision": tm_scr["precision"],
                "scr_recall": tm_scr["recall"],
                "scr_specificity": tm_scr["specificity"],
                "scr_f1": tm_scr["f1"],
                "scr_bal_acc": tm_scr["balanced_accuracy"],
                "scr_cm": json.dumps(tm_scr["confusion_matrix"]),
                "ref050_recall": tm_ref["recall"],
                "ref050_f1": tm_ref["f1"],
            })

    val_df = pd.DataFrame(val_rows)
    # Rank model families strictly by val_pr_auc per experiment (pre-test rule)
    val_df["val_pr_rank_within_exp"] = (
        val_df.groupby("experiment_id")["val_pr_auc"]
        .rank(ascending=False, method="min")
        .astype(int)
    )

    sens_rows: list[dict[str, Any]] = []
    for exp_id in SENSITIVITY_EXPERIMENTS:
        for fam in MODEL_FAMILIES:
            rec = records[(fam, "sensitivity", exp_id)]
            rs = rec.run_summary
            tm = rs["test_metrics"]
            th = rs["threshold_selection"]
            w_ind, _ = generate_stratified_bootstrap_indices(rec.y_true, n_bootstrap=n_bootstrap, seed=seed)
            pr_reps, roc_reps = compute_bootstrap_metric_replicates(rec.y_true, rec.y_prob, w_ind)
            pr_ci = summarize_bootstrap_ci(tm["pr_auc"], pr_reps)
            roc_ci = summarize_bootstrap_ci(tm["roc_auc"], roc_reps)
            tm_f1 = tm["thresholded"]["tau_f1"]
            tm_scr = tm["thresholded"]["tau_screen"]
            sens_rows.append({
                "experiment_id": exp_id,
                "model_family": fam,
                "test_rows": rs["partitions"]["test"]["rows"],
                "positive_pct": rs["partitions"]["test"]["positive_pct"],
                "selected_config": rs["selected_configuration"]["config_id"],
                "test_pr_auc": pr_ci["point"],
                "pr_ci_lower": pr_ci["ci_lower"],
                "pr_ci_upper": pr_ci["ci_upper"],
                "test_roc_auc": roc_ci["point"],
                "roc_ci_lower": roc_ci["ci_lower"],
                "roc_ci_upper": roc_ci["ci_upper"],
                "test_brier": tm["brier_score"],
                "tau_f1": th["tau_f1"]["threshold"],
                "f1_score": tm_f1["f1"],
                "tau_screen": th["tau_screen"]["threshold"],
                "scr_recall": tm_scr["recall"],
                "scr_specificity": tm_scr["specificity"],
            })

    dedup_rows: list[dict[str, Any]] = []
    for exp_id in DEDUP_EXPERIMENTS:
        for fam in MODEL_FAMILIES:
            rec = records[(fam, "dedup", exp_id)]
            rs = rec.run_summary
            tm = rs["test_metrics"]
            th = rs["threshold_selection"]
            pr_reps, roc_reps = dedup_boot_cache[(fam, "dedup", exp_id)]
            pr_ci = summarize_bootstrap_ci(tm["pr_auc"], pr_reps)
            roc_ci = summarize_bootstrap_ci(tm["roc_auc"], roc_reps)
            tm_f1 = tm["thresholded"]["tau_f1"]
            tm_scr = tm["thresholded"]["tau_screen"]
            dedup_rows.append({
                "experiment_id": exp_id,
                "model_family": fam,
                "test_rows": rs["partitions"]["test"]["rows"],
                "positive_pct": rs["partitions"]["test"]["positive_pct"],
                "selected_config": rs["selected_configuration"]["config_id"],
                "test_pr_auc": pr_ci["point"],
                "pr_ci_lower": pr_ci["ci_lower"],
                "pr_ci_upper": pr_ci["ci_upper"],
                "test_roc_auc": roc_ci["point"],
                "roc_ci_lower": roc_ci["ci_lower"],
                "roc_ci_upper": roc_ci["ci_upper"],
                "test_brier": tm["brier_score"],
                "tau_f1": th["tau_f1"]["threshold"],
                "f1_score": tm_f1["f1"],
                "tau_screen": th["tau_screen"]["threshold"],
                "scr_recall": tm_scr["recall"],
                "scr_specificity": tm_scr["specificity"],
            })

    return pd.DataFrame(primary_rows), val_df, pd.DataFrame(sens_rows), pd.DataFrame(dedup_rows)


def generate_comparison_figures(
    primary_df: pd.DataFrame,
    primary_boot_df: pd.DataFrame,
    sens_df: pd.DataFrame,
    dedup_df: pd.DataFrame,
    records: dict[tuple[str, str, str], LoadedRunRecord],
    figures_dir: Path,
) -> dict[str, str]:
    """Generate six publication-quality comparison figures strictly from saved results."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.labelsize": 10,
        "legend.fontsize": 9,
        "figure.dpi": 150,
    })
    palette = {
        "logistic_regression": "#2b5c8f",
        "random_forest": "#2e8b57",
        "xgboost": "#d95f02",
    }
    saved_paths: dict[str, str] = {}

    # 1 & 2: Primary PR-AUC and ROC-AUC grouped bar plots with 95% CIs
    x = np.arange(len(PRIMARY_EXPERIMENTS))
    width = 0.26
    for metric_col, low_col, high_col, title, ylabel, fname, ref_line in (
        (
            "test_pr_auc",
            "pr_ci_lower",
            "pr_ci_upper",
            "Primary Benchmark Test PR-AUC (n = 37,867, 95% Stratified Bootstrap CI)",
            "PR-AUC (Average Precision)",
            "fig1_primary_pr_auc_comparison.png",
            5291 / 37867,
        ),
        (
            "test_roc_auc",
            "roc_ci_lower",
            "roc_ci_upper",
            "Primary Benchmark Test ROC-AUC (n = 37,867, 95% Stratified Bootstrap CI)",
            "ROC-AUC",
            "fig2_primary_roc_auc_comparison.png",
            0.50,
        ),
    ):
        fig, ax = plt.subplots(figsize=(12, 5.2))
        for i, fam in enumerate(MODEL_FAMILIES):
            sub = primary_df.loc[primary_df["model_family"] == fam].set_index("experiment_id").loc[list(PRIMARY_EXPERIMENTS)]
            vals = sub[metric_col].to_numpy()
            yerr = np.vstack([vals - sub[low_col].to_numpy(), sub[high_col].to_numpy() - vals])
            ax.bar(
                x + (i - 1) * width,
                vals,
                width=width,
                yerr=yerr,
                capsize=3,
                color=palette[fam],
                label=MODEL_DISPLAY_NAMES[fam],
                alpha=0.92,
            )
        ax.axhline(ref_line, color="#555555", linestyle="--", linewidth=1.1, label=f"Chance Baseline ({ref_line:.4f})")
        ax.set_xticks(x)
        ax.set_xticklabels(PRIMARY_EXPERIMENTS)
        ax.set_xlabel("Experiment (Feature Group)")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.set_ylim(0.0 if metric_col == "test_pr_auc" else 0.45, 0.50 if metric_col == "test_pr_auc" else 0.90)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        ax.legend(frameon=True, loc="upper left")
        fig.tight_layout()
        out_p = figures_dir / fname
        fig.savefig(out_p, dpi=180)
        plt.close(fig)
        saved_paths[fname] = str(out_p)

    # 3: Paired bootstrap delta forest plot (24 primary confirmatory contrasts)
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 8.5), sharey=True)
    y_pos = np.arange(len(primary_boot_df))[::-1]
    labels = [
        f"{r['comparison']} [{'*' if r['pr_significant_holm_05'] else 'ns'}]"
        for _, r in primary_boot_df.iterrows()
    ]
    for ax, d_col, l_col, h_col, sig_col, title_txt in (
        (axes[0], "delta_pr_auc", "pr_ci_lower", "pr_ci_upper", "pr_significant_holm_05", "Delta PR-AUC (95% Paired Bootstrap CI, Holm m=24)"),
        (axes[1], "delta_roc_auc", "roc_ci_lower", "roc_ci_upper", "roc_significant_holm_05", "Delta ROC-AUC (95% Paired Bootstrap CI, Holm m=24)"),
    ):
        for idx_row, (_, row) in enumerate(primary_boot_df.iterrows()):
            yp_val = y_pos[idx_row]
            pt = row[d_col]
            lo = pt - row[l_col]
            hi = row[h_col] - pt
            clr = "#1b7837" if row[sig_col] and pt > 0 else ("#b2182b" if row[sig_col] else "#636363")
            ax.errorbar(pt, yp_val, xerr=[[lo], [hi]], fmt="o", color=clr, ecolor=clr, elinewidth=1.6, capsize=3, markersize=5)
        ax.axvline(0.0, color="#222222", linestyle="--", linewidth=1.1)
        ax.axhline(8.5, color="#888888", linestyle="-.", linewidth=0.9)
        ax.set_xlabel("Paired Difference (A - B)")
        ax.set_title(title_txt)
        ax.grid(axis="x", linestyle=":", alpha=0.5)
    axes[0].set_yticks(y_pos)
    axes[0].set_yticklabels(labels, fontsize=8.5)
    fig.suptitle("Confirmatory Paired Contrasts on Primary Test Set (n = 37,867, B = 1,000, seed = 42)", fontsize=13)
    fig.tight_layout()
    p3 = figures_dir / "fig3_paired_bootstrap_differences.png"
    fig.savefig(p3, dpi=180)
    plt.close(fig)
    saved_paths["fig3_paired_bootstrap_differences.png"] = str(p3)

    # 4: Feature-group progression & sensitivity/dedup stability (descriptive panel)
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), sharey=True)
    prog_exps = ("D0", "A", "B-S2", "B-S1", "B", "C-S2", "C-S1", "C")
    xp = np.arange(len(prog_exps))
    for fam in MODEL_FAMILIES:
        sub = primary_df.loc[primary_df["model_family"] == fam].set_index("experiment_id").loc[list(prog_exps)]
        axes[0].plot(xp, sub["test_pr_auc"], marker="o", linewidth=2.0, color=palette[fam], label=MODEL_DISPLAY_NAMES[fam])
    axes[0].set_xticks(xp)
    axes[0].set_xticklabels(prog_exps)
    axes[0].set_xlabel("Primary Feature Set")
    axes[0].set_ylabel("Test PR-AUC")
    axes[0].set_title("Primary Feature-Group Progression & S1/S2 Ablation")
    axes[0].grid(True, linestyle=":", alpha=0.5)
    axes[0].legend(loc="lower right")

    sens_exps = ("A", "B-S2", "B-S1", "B", "C-S2", "C-S1")
    xs = np.arange(len(sens_exps))
    for fam in MODEL_FAMILIES:
        sub_s = sens_df.loc[sens_df["model_family"] == fam].set_index("experiment_id").loc[list(sens_exps)]
        axes[1].plot(xs, sub_s["test_pr_auc"], marker="s", linestyle="-", linewidth=1.8, color=palette[fam], label=f"{MODEL_DISPLAY_NAMES[fam]} (Own-Sig)")
    axes[1].set_xticks(xs)
    axes[1].set_xticklabels(sens_exps)
    axes[1].set_xlabel("Own-Signature Sensitivity Track (Distinct Test Sets)")
    axes[1].set_title("Descriptive Generalization to Unseen Signatures (mode='sensitivity')")
    axes[1].grid(True, linestyle=":", alpha=0.5)
    axes[1].legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    p4 = figures_dir / "fig4_feature_group_ablation_and_sensitivity.png"
    fig.savefig(p4, dpi=180)
    plt.close(fig)
    saved_paths["fig4_feature_group_ablation_and_sensitivity.png"] = str(p4)

    # 5: Screening Recall vs Specificity trade-off at validation-frozen tau_screen
    fig, ax = plt.subplots(figsize=(8.8, 5.6))
    markers = {"A": "v", "B": "s", "C": "o", "B-S1": "^", "C-S1": "D", "B-S2": "<", "C-S2": ">"}
    sub_scr = primary_df.loc[primary_df["experiment_id"].isin(list(markers.keys()))]
    for _, row in sub_scr.iterrows():
        fam = row["model_family"]
        exp = row["experiment_id"]
        ax.scatter(
            row["scr_specificity"],
            row["scr_recall"],
            color=palette[fam],
            marker=markers[exp],
            s=75,
            alpha=0.9,
        )
        if exp in ("A", "C", "C-S2"):
            ax.annotate(f"{exp}-{fam[:3].upper()}", (row["scr_specificity"] + 0.004, row["scr_recall"] + 0.0012), fontsize=7.5)
    ax.axhline(0.75, color="#b2182b", linestyle="--", linewidth=1.2, label="Validation Screening Target (Recall = 0.75)")
    for fam in MODEL_FAMILIES:
        ax.scatter([], [], color=palette[fam], marker="o", s=70, label=MODEL_DISPLAY_NAMES[fam])
    ax.set_xlabel("Test Specificity (Frozen tau_screen)")
    ax.set_ylabel("Test Recall / Sensitivity (Frozen tau_screen)")
    ax.set_title("Primary High-Sensitivity Screening Trade-off (Frozen Validation tau_screen)")
    ax.set_xlim(0.54, 0.79)
    ax.set_ylim(0.725, 0.775)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="lower left", frameon=True)
    fig.tight_layout()
    p5 = figures_dir / "fig5_screening_recall_specificity.png"
    fig.savefig(p5, dpi=180)
    plt.close(fig)
    saved_paths["fig5_screening_recall_specificity.png"] = str(p5)

    # 6: Calibration Comparison — Primary Brier Scores & Primary C Reliability Curve
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2))
    xb = np.arange(len(PRIMARY_EXPERIMENTS))
    for i, fam in enumerate(MODEL_FAMILIES):
        sub = primary_df.loc[primary_df["model_family"] == fam].set_index("experiment_id").loc[list(PRIMARY_EXPERIMENTS)]
        axes[0].bar(xb + (i - 1) * 0.26, sub["test_brier"], width=0.26, color=palette[fam], label=MODEL_DISPLAY_NAMES[fam])
    axes[0].set_xticks(xb)
    axes[0].set_xticklabels(PRIMARY_EXPERIMENTS)
    axes[0].set_xlabel("Primary Experiment")
    axes[0].set_ylabel("Test Brier Score (Lower is Better)")
    axes[0].set_title("Test Brier Score (Note High Brier When Cost-Weighted Config Won Val)")
    axes[0].grid(axis="y", linestyle=":", alpha=0.5)
    axes[0].legend(loc="upper right")

    axes[1].plot([0, 1], [0, 1], "k--", linewidth=1.0, label="Perfect Calibration")
    for fam in MODEL_FAMILIES:
        rec_c = records[(fam, "primary", "C")]
        prob_true, prob_pred = calibration_curve(rec_c.y_true, rec_c.y_prob, n_bins=10, strategy="quantile")
        brier_val = rec_c.run_summary["test_metrics"]["brier_score"]
        axes[1].plot(
            prob_pred,
            prob_true,
            marker="o",
            linewidth=2.0,
            color=palette[fam],
            label=f"{MODEL_DISPLAY_NAMES[fam]} (Brier={brier_val:.4f})",
        )
    axes[1].set_xlabel("Mean Predicted Probability (Decile Bin)")
    axes[1].set_ylabel("Observed Diabetes_binary=1 Frequency")
    axes[1].set_title("Primary C (21 Features) Reliability Curve on Test (n = 37,867)")
    axes[1].grid(True, linestyle=":", alpha=0.5)
    axes[1].legend(loc="upper left")
    fig.tight_layout()
    p6 = figures_dir / "fig6_calibration_brier_and_reliability.png"
    fig.savefig(p6, dpi=180)
    plt.close(fig)
    saved_paths["fig6_calibration_brier_and_reliability.png"] = str(p6)

    return saved_paths


def run_model_comparison(
    artifacts_dir: Path = DEFAULT_PHASE3_ARTIFACTS_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    n_bootstrap: int = DEFAULT_BOOTSTRAP_B,
    seed: int = RANDOM_SEED,
    generate_plots: bool = True,
) -> dict[str, Any]:
    """Execute complete Phase 3 Step 5 comparison and statistical testing pipeline."""
    records, alignment_manifest = load_and_verify_saved_runs(
        artifacts_dir=artifacts_dir,
        processed_dir=processed_dir,
    )

    # Generate stratified paired bootstrap weights ONCE for primary and dedup_c
    prim_y = records[("logistic_regression", "primary", "C")].y_true
    prim_weights, prim_digest = generate_stratified_bootstrap_indices(
        prim_y, n_bootstrap=n_bootstrap, seed=seed
    )
    prim_boot_cache: dict[tuple[str, str, str], tuple[np.ndarray, np.ndarray]] = {}
    for fam in MODEL_FAMILIES:
        for exp_id in PRIMARY_EXPERIMENTS:
            rec = records[(fam, "primary", exp_id)]
            prim_boot_cache[(fam, "primary", exp_id)] = compute_bootstrap_metric_replicates(
                rec.y_true, rec.y_prob, prim_weights
            )

    dedup_y = records[("logistic_regression", "dedup", "C")].y_true
    dedup_weights, dedup_digest = generate_stratified_bootstrap_indices(
        dedup_y, n_bootstrap=n_bootstrap, seed=seed
    )
    dedup_boot_cache: dict[tuple[str, str, str], tuple[np.ndarray, np.ndarray]] = {}
    for fam in MODEL_FAMILIES:
        for exp_id in DEDUP_EXPERIMENTS:
            rec = records[(fam, "dedup", exp_id)]
            dedup_boot_cache[(fam, "dedup", exp_id)] = compute_bootstrap_metric_replicates(
                rec.y_true, rec.y_prob, dedup_weights
            )

    # 1. Primary Confirmatory Family (m = 24)
    prim_boot_df, prim_mcnemar_df = _evaluate_paired_family(
        build_primary_confirmatory_specs(), "primary", records, prim_boot_cache
    )
    # 2. Secondary Paired Sensitivity Family on primary split (m_3 = 18)
    sec_boot_df, sec_mcnemar_df = _evaluate_paired_family(
        build_secondary_sensitivity_specs(), "primary", records, prim_boot_cache
    )
    # 3. Exploratory Within-dedup_c Paired Sensitivity (m_dedup = 9)
    dedup_boot_df, dedup_mcnemar_df = _evaluate_paired_family(
        build_dedup_exploratory_specs(), "dedup", records, dedup_boot_cache
    )

    # 4. Descriptive summary tables & validation ranking
    primary_df, val_df, sens_df, dedup_df = _build_descriptive_tables(
        records, prim_boot_cache, dedup_boot_cache, n_bootstrap=n_bootstrap, seed=seed
    )

    # Persist structured tables and metadata
    output_dir.mkdir(parents=True, exist_ok=True)
    primary_df.to_csv(output_dir / "primary_metrics_with_ci.csv", index=False)
    val_df.to_csv(output_dir / "validation_selection_summary.csv", index=False)
    prim_boot_df.to_csv(output_dir / "primary_confirmatory_bootstrap_m24.csv", index=False)
    prim_mcnemar_df.to_csv(output_dir / "primary_mcnemar_m24_m48.csv", index=False)
    sec_boot_df.to_csv(output_dir / "secondary_sensitivity_bootstrap_m18.csv", index=False)
    sec_mcnemar_df.to_csv(output_dir / "secondary_sensitivity_mcnemar_m18.csv", index=False)
    sens_df.to_csv(output_dir / "own_signature_sensitivity_ci.csv", index=False)
    dedup_df.to_csv(output_dir / "dedup_descriptive_ci.csv", index=False)
    dedup_boot_df.to_csv(output_dir / "dedup_exploratory_bootstrap_m9.csv", index=False)
    dedup_mcnemar_df.to_csv(output_dir / "dedup_exploratory_mcnemar_m9.csv", index=False)
    (output_dir / "alignment_manifest.json").write_text(
        json.dumps(alignment_manifest, indent=2), encoding="utf-8"
    )

    figure_paths: dict[str, str] = {}
    if generate_plots:
        figure_paths = generate_comparison_figures(
            primary_df=primary_df,
            primary_boot_df=prim_boot_df,
            sens_df=sens_df,
            dedup_df=dedup_df,
            records=records,
            figures_dir=output_dir / "figures",
        )

    # Validation-based overall primary winner count (strictly pre-test)
    val_winners = val_df.loc[val_df["val_pr_rank_within_exp"] == 1, ["experiment_id", "model_family", "val_pr_auc"]]
    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_reference": "reports/phase3_modeling_protocol.md",
        "random_seed": seed,
        "n_bootstrap": n_bootstrap,
        "environment": {
            "python_version": platform.python_version(),
            "numpy_version": np.__version__,
            "pandas_version": pd.__version__,
            "scipy_version": scipy.__version__,
            "matplotlib_version": matplotlib.__version__,
        },
        "bootstrap_replicate_digests": {
            "primary_sha256": prim_digest,
            "dedup_sha256": dedup_digest,
        },
        "multiplicity_families": {
            "primary_confirmatory_pr_auc_m": len(prim_boot_df),
            "primary_confirmatory_roc_auc_m": len(prim_boot_df),
            "primary_mcnemar_per_threshold_m": int((prim_mcnemar_df["threshold_policy"] == "tau_f1").sum()),
            "primary_mcnemar_combined_m": len(prim_mcnemar_df),
            "secondary_sensitivity_m": len(sec_boot_df),
            "dedup_exploratory_m": len(dedup_boot_df),
        },
        "validation_selected_family_by_experiment": val_winners.to_dict(orient="records"),
        "alignment_manifest": alignment_manifest,
        "generated_figures": figure_paths,
    }
    (output_dir / "comparison_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for Phase 3 Step 5 model comparison."""
    parser = argparse.ArgumentParser(
        description="Run Phase 3 Step 5 paired model comparison and statistical tests."
    )
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_PHASE3_ARTIFACTS_DIR)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--n-bootstrap", type=int, default=DEFAULT_BOOTSTRAP_B)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument("--no-plots", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    manifest = run_model_comparison(
        artifacts_dir=args.artifacts_dir,
        processed_dir=args.processed_dir,
        output_dir=args.output_dir,
        n_bootstrap=args.n_bootstrap,
        seed=args.seed,
        generate_plots=not args.no_plots,
    )
    mf = manifest["multiplicity_families"]
    print(
        f"Completed Phase 3 Step 5 statistical comparison: "
        f"primary_m={mf['primary_confirmatory_pr_auc_m']}, "
        f"mcnemar_m={mf['primary_mcnemar_combined_m']}, "
        f"secondary_sens_m={mf['secondary_sensitivity_m']}, "
        f"dedup_m={mf['dedup_exploratory_m']}."
    )
    print(f"Outputs written to: {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
