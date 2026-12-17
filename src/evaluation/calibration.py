"""Phase 3, Step 6: Probability calibration analysis and anomaly investigation.

Evaluates saved full-precision test probabilities across Logistic Regression,
Random Forest, and XGBoost without modifying existing predictions, retraining
models, or applying unapproved post-hoc calibration transforms:

- Brier score, Brier Skill Score (BSS), and log loss
- Logistic recalibration intercept (given slope=1 and joint) and calibration slope
- Expected Calibration Error (ECE) and Maximum Calibration Error (MCE) under both
  10-bin equal-width and 10-bin quantile schemes
- Diagnostic investigation of the primary/C-S2 XGBoost Brier anomaly (0.1827)
- Publication-quality reliability diagrams and Brier/ECE diagnostic figures
"""

from __future__ import annotations

import argparse
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import sklearn
from scipy.optimize import minimize_scalar
from sklearn.calibration import calibration_curve
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss

from src.data.feature_groups import DEDUP_ROW_ID_COL, ROW_ID_COL
from src.data.validation import compute_file_sha256
from src.evaluation.model_comparison import (
    DEDUP_EXPERIMENTS,
    DEFAULT_PHASE3_ARTIFACTS_DIR,
    MODEL_DISPLAY_NAMES,
    MODEL_FAMILIES,
    PRIMARY_EXPERIMENTS,
)

DEFAULT_CALIBRATION_OUTPUT_DIR = DEFAULT_PHASE3_ARTIFACTS_DIR / "calibration"
PROB_EPS = 1e-12
DEFAULT_N_BINS = 10


def _clip_probabilities(y_prob: np.ndarray, eps: float = PROB_EPS) -> np.ndarray:
    """Validate finite probabilities in [0, 1] and clip strictly to (eps, 1 - eps)."""
    yp = np.asarray(y_prob, dtype=np.float64)
    if yp.ndim != 1 or len(yp) == 0:
        raise ValueError("y_prob must be a non-empty 1-D array.")
    if not np.all(np.isfinite(yp)):
        raise ValueError("y_prob contains NaN or infinite values.")
    if np.any((yp < 0.0) | (yp > 1.0)):
        raise ValueError("y_prob values must lie within [0.0, 1.0].")
    return np.clip(yp, eps, 1.0 - eps)


def _validate_binary_targets(y_true: np.ndarray, expected_len: int) -> np.ndarray:
    """Validate 1-D binary ground truth {0, 1} matching expected length."""
    yt = np.asarray(y_true, dtype=np.int64)
    if yt.ndim != 1 or len(yt) != expected_len:
        raise ValueError(f"y_true must be 1-D with length {expected_len}; got shape {yt.shape}.")
    unique_labels = set(np.unique(yt).tolist())
    if not unique_labels.issubset({0, 1}):
        raise ValueError(f"y_true must contain only {{0, 1}}; found {sorted(unique_labels)}.")
    return yt


def compute_calibration_intercept_and_slope(
    y_true: np.ndarray,
    y_prob: np.ndarray,
) -> dict[str, float]:
    """Compute logistic recalibration slope/intercept and intercept-at-slope-1.

    - Joint model: ``logit(P(Y=1)) = b0 + b1 * logit(p_hat)`` via unregularized LogisticRegression
      (``C=1e12``) -> returns ``calibration_intercept_joint`` and ``calibration_slope``.
    - Calibration-in-the-large intercept (slope fixed to 1.0): solves
      ``mean(sigmoid(logit(p_hat) + alpha)) = mean(y_true)`` -> returns
      ``calibration_intercept_at_slope1`` (ideal = 0.0).
    """
    yp_clip = _clip_probabilities(y_prob)
    yt = _validate_binary_targets(y_true, len(yp_clip))
    if len(np.unique(yt)) < 2:
        raise ValueError("Both classes {0, 1} are required to estimate calibration slope and intercept.")

    logits = np.log(yp_clip / (1.0 - yp_clip))
    lr = LogisticRegression(C=1e12, solver="lbfgs", max_iter=1000)
    lr.fit(logits.reshape(-1, 1), yt)
    slope = float(lr.coef_[0, 0])
    intercept_joint = float(lr.intercept_[0])

    # Exact offset alpha solving mean(sigmoid(logits + alpha)) == prevalence
    target_prev = float(np.mean(yt))

    def _sq_err(alpha: float) -> float:
        shifted = np.clip(logits + alpha, -40.0, 40.0)
        p_adj = 1.0 / (1.0 + np.exp(-shifted))
        return float((np.mean(p_adj) - target_prev) ** 2)

    res = minimize_scalar(_sq_err, bounds=(-20.0, 20.0), method="bounded")
    intercept_at_1 = float(res.x)

    return {
        "calibration_slope": slope,
        "calibration_intercept_joint": intercept_joint,
        "calibration_intercept_at_slope1": intercept_at_1,
    }


def compute_binned_calibration_table(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bins: int = DEFAULT_N_BINS,
    strategy: str = "uniform",
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Compute per-bin calibration reliability statistics, ECE, and MCE.

    Supports ``strategy='uniform'`` (equal-width bins on [0, 1]) and
    ``strategy='quantile'`` (equal-count decile bins).
    """
    yp = _clip_probabilities(y_prob, eps=0.0) if np.all((y_prob >= 0.0) & (y_prob <= 1.0)) else _clip_probabilities(y_prob)
    yt = _validate_binary_targets(y_true, len(yp))
    if n_bins < 2:
        raise ValueError(f"n_bins must be >= 2; got {n_bins}.")

    if strategy == "uniform":
        edges = np.linspace(0.0, 1.0, n_bins + 1)
        # Map 1.0 cleanly into final bin
        bin_ids = np.clip(np.digitize(yp, edges[1:-1], right=False), 0, n_bins - 1)
    elif strategy == "quantile":
        quantiles = np.linspace(0.0, 1.0, n_bins + 1)
        edges = np.quantile(yp, quantiles)
        edges[0] = 0.0
        edges[-1] = 1.0
        # Ensure strictly non-decreasing edges; assign via rank when duplicate quantiles occur
        if len(np.unique(edges)) < len(edges):
            ranks = pd.Series(yp).rank(method="first").to_numpy()
            bin_ids = np.clip(np.floor((ranks - 1) / len(yp) * n_bins).astype(np.int64), 0, n_bins - 1)
        else:
            bin_ids = np.clip(np.digitize(yp, edges[1:-1], right=False), 0, n_bins - 1)
    else:
        raise ValueError(f"Unsupported strategy '{strategy}'; expected 'uniform' or 'quantile'.")

    rows: list[dict[str, Any]] = []
    n_total = len(yt)
    ece = 0.0
    mce = 0.0

    for b in range(n_bins):
        mask = bin_ids == b
        count = int(np.sum(mask))
        low_edge = float(edges[b])
        high_edge = float(edges[b + 1])
        if count > 0:
            mean_pred = float(np.mean(yp[mask]))
            obs_rate = float(np.mean(yt[mask]))
            abs_gap = abs(obs_rate - mean_pred)
            ece += (count / n_total) * abs_gap
            mce = max(mce, abs_gap)
        else:
            mean_pred = np.nan
            obs_rate = np.nan
            abs_gap = np.nan
        rows.append({
            "bin_index": b,
            "strategy": strategy,
            "bin_lower": low_edge,
            "bin_upper": high_edge,
            "count": count,
            "proportion": float(count / n_total),
            "mean_predicted_prob": mean_pred,
            "observed_prevalence": obs_rate,
            "abs_calibration_gap": abs_gap,
        })

    summary = {
        f"ece_{strategy}_{n_bins}": float(ece),
        f"mce_{strategy}_{n_bins}": float(mce),
        f"non_empty_bins_{strategy}_{n_bins}": int(sum(1 for r in rows if r["count"] > 0)),
    }
    return pd.DataFrame(rows), summary


def evaluate_probability_calibration(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bins: int = DEFAULT_N_BINS,
) -> tuple[dict[str, float], pd.DataFrame]:
    """Compute complete probability calibration metrics and binned reliability tables."""
    yp_raw = np.asarray(y_prob, dtype=np.float64)
    yp_clip = _clip_probabilities(yp_raw)
    yt = _validate_binary_targets(y_true, len(yp_raw))

    obs_prev = float(np.mean(yt))
    mean_pred = float(np.mean(yp_raw))
    brier = float(brier_score_loss(yt, yp_raw, pos_label=1))
    brier_ref = obs_prev * (1.0 - obs_prev)
    brier_skill = float(1.0 - (brier / brier_ref)) if brier_ref > 0.0 else 0.0
    ll = float(log_loss(yt, yp_clip, labels=[0, 1]))

    slope_intercept = compute_calibration_intercept_and_slope(yt, yp_raw)
    df_unif, sum_unif = compute_binned_calibration_table(yt, yp_raw, n_bins=n_bins, strategy="uniform")
    df_quant, sum_quant = compute_binned_calibration_table(yt, yp_raw, n_bins=n_bins, strategy="quantile")

    metrics = {
        "n_rows": int(len(yt)),
        "observed_prevalence": obs_prev,
        "mean_predicted_prob": mean_pred,
        "calibration_in_the_large_diff": float(mean_pred - obs_prev),
        "brier_score": brier,
        "brier_climatology_ref": brier_ref,
        "brier_skill_score": brier_skill,
        "log_loss": ll,
        **slope_intercept,
        **sum_unif,
        **sum_quant,
    }
    bins_df = pd.concat([df_unif, df_quant], ignore_index=True)
    return metrics, bins_df


def investigate_cs2_xgboost_anomaly(
    artifacts_dir: Path = DEFAULT_PHASE3_ARTIFACTS_DIR,
) -> dict[str, Any]:
    """Audit the primary/C-S2 XGBoost Brier score (0.1827) against validation configs & models."""
    val_cfg_path = artifacts_dir / "xgboost" / "primary" / "C-S2" / "validation_configs.json"
    val_cfgs = json.loads(val_cfg_path.read_text(encoding="utf-8"))

    # Verify alignment across LR, RF, XGB on primary/C-S2
    preds_map: dict[str, pd.DataFrame] = {}
    for fam in MODEL_FAMILIES:
        preds_map[fam] = pd.read_csv(artifacts_dir / fam / "primary" / "C-S2" / "test_predictions.csv")

    ref_ids = preds_map["logistic_regression"][ROW_ID_COL].to_numpy(dtype=np.int64)
    ref_y = preds_map["logistic_regression"]["y_true"].to_numpy(dtype=np.int64)
    for fam in ("random_forest", "xgboost"):
        assert np.array_equal(preds_map[fam][ROW_ID_COL].to_numpy(dtype=np.int64), ref_ids)
        assert np.array_equal(preds_map[fam]["y_true"].to_numpy(dtype=np.int64), ref_y)

    xgb_run_sum = json.loads((artifacts_dir / "xgboost" / "primary" / "C-S2" / "run_summary.json").read_text(encoding="utf-8"))
    xgb_yp = preds_map["xgboost"]["y_prob"].to_numpy(dtype=np.float64)
    xgb_metrics, _ = evaluate_probability_calibration(ref_y, xgb_yp)

    best_unweighted = max(
        [c for c in val_cfgs if c["config"]["scale_pos_weight_mode"] == "unit"],
        key=lambda c: c["val_ranking"]["pr_auc"],
    )
    selected_cfg = max(val_cfgs, key=lambda c: c["val_ranking"]["pr_auc"])
    spw = float(selected_cfg["config"]["scale_pos_weight"])
    theoretical_logit_shift = float(np.log(spw))

    return {
        "alignment_verified": True,
        "test_rows": int(len(ref_y)),
        "observed_test_prevalence": float(np.mean(ref_y)),
        "selected_config_id": selected_cfg["config_id"],
        "scale_pos_weight": spw,
        "theoretical_log_odds_shift": theoretical_logit_shift,
        "selected_val_pr_auc": float(selected_cfg["val_ranking"]["pr_auc"]),
        "selected_val_brier": float(selected_cfg["val_ranking"]["brier_score"]),
        "best_unweighted_config_id": best_unweighted["config_id"],
        "best_unweighted_val_pr_auc": float(best_unweighted["val_ranking"]["pr_auc"]),
        "best_unweighted_val_brier": float(best_unweighted["val_ranking"]["brier_score"]),
        "val_pr_auc_margin_over_best_unweighted": float(
            selected_cfg["val_ranking"]["pr_auc"] - best_unweighted["val_ranking"]["pr_auc"]
        ),
        "selected_test_calibration": xgb_metrics,
        "saved_run_summary_test_brier": float(xgb_run_sum["test_metrics"]["brier_score"]),
        "all_8_val_configs": [
            {
                "config_id": c["config_id"],
                "scale_pos_weight_mode": c["config"]["scale_pos_weight_mode"],
                "scale_pos_weight": float(c["config"]["scale_pos_weight"]),
                "val_pr_auc": float(c["val_ranking"]["pr_auc"]),
                "val_roc_auc": float(c["val_ranking"]["roc_auc"]),
                "val_brier": float(c["val_ranking"]["brier_score"]),
            }
            for c in val_cfgs
        ],
        "root_cause_conclusion": (
            "Not a bug or alignment defect. Validation PR-AUC selected xgb_d3_lr0.1_balanced "
            f"(PR-AUC {selected_cfg['val_ranking']['pr_auc']:.6f}) over xgb_d3_lr0.05_unweighted "
            f"({best_unweighted['val_ranking']['pr_auc']:.6f}, margin +0.000461). Setting "
            f"scale_pos_weight={spw:.4f} intentionally shifts log-odds by +ln(w)=+{theoretical_logit_shift:.4f}, "
            f"lifting mean test probability to {xgb_metrics['mean_predicted_prob']:.4f} vs observed "
            f"{xgb_metrics['observed_prevalence']:.4f} (intercept_at_slope1={xgb_metrics['calibration_intercept_at_slope1']:.4f}) "
            "and degrading Brier score from ~0.100 to 0.1827 while preserving ranking order."
        ),
    }


def _generate_calibration_figures(
    summary_df: pd.DataFrame,
    cs2_info: dict[str, Any],
    prim_c_preds: dict[str, tuple[np.ndarray, np.ndarray]],
    cs2_preds: dict[str, tuple[np.ndarray, np.ndarray]],
    figures_dir: Path,
) -> dict[str, str]:
    """Generate publication-quality reliability and calibration diagnostic charts."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "figure.dpi": 150})
    palette = {
        "logistic_regression": "#2b5c8f",
        "random_forest": "#2e8b57",
        "xgboost": "#d95f02",
    }
    saved: dict[str, str] = {}

    # Figure 1: Primary C reliability diagrams (quantile & uniform) + prob density
    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.8))
    axes[0].plot([0, 1], [0, 1], "k--", linewidth=1.0, label="Perfect Calibration")
    axes[1].plot([0, 1], [0, 1], "k--", linewidth=1.0, label="Perfect Calibration")
    sub_c = summary_df.loc[(summary_df["split_mode"] == "primary") & (summary_df["experiment_id"] == "C")].set_index("model_family")

    for fam in MODEL_FAMILIES:
        yt, yp = prim_c_preds[fam]
        row = sub_c.loc[fam]
        pt_q, pp_q = calibration_curve(yt, yp, n_bins=10, strategy="quantile")
        axes[0].plot(pp_q, pt_q, marker="o", linewidth=2.0, color=palette[fam], label=f"{MODEL_DISPLAY_NAMES[fam]} (ECEq={row['ece_quantile_10']:.4f})")
        pt_u, pp_u = calibration_curve(yt, yp, n_bins=10, strategy="uniform")
        axes[1].plot(pp_u, pt_u, marker="s", linewidth=2.0, color=palette[fam], label=f"{MODEL_DISPLAY_NAMES[fam]} (ECEu={row['ece_uniform_10']:.4f})")
        axes[2].hist(yp, bins=25, range=(0, 1), density=True, histtype="step", linewidth=1.8, color=palette[fam], label=MODEL_DISPLAY_NAMES[fam])

    axes[0].set_title("Primary C: 10-Bin Quantile Reliability")
    axes[0].set_xlabel("Mean Predicted Probability")
    axes[0].set_ylabel("Observed Positive Fraction")
    axes[0].set_xlim(0, 0.7)
    axes[0].set_ylim(0, 0.7)
    axes[0].grid(True, linestyle=":", alpha=0.5)
    axes[0].legend(fontsize=8)

    axes[1].set_title("Primary C: 10-Bin Uniform Reliability")
    axes[1].set_xlabel("Mean Predicted Probability")
    axes[1].set_xlim(0, 1.0)
    axes[1].set_ylim(0, 1.0)
    axes[1].grid(True, linestyle=":", alpha=0.5)
    axes[1].legend(fontsize=8)

    axes[2].axvline(float(np.mean(prim_c_preds["xgboost"][0])), color="k", linestyle="--", linewidth=1.0, label="Observed Prevalence (0.1397)")
    axes[2].set_title("Primary C: Predicted Probability Density")
    axes[2].set_xlabel("Predicted Probability")
    axes[2].set_ylabel("Density")
    axes[2].grid(True, linestyle=":", alpha=0.5)
    axes[2].legend(fontsize=8)

    fig.suptitle("Calibration Diagnostics on Primary Combined Model C (n = 37,867)", fontsize=12)
    fig.tight_layout()
    p1 = figures_dir / "cal_fig1_primary_c_reliability.png"
    fig.savefig(p1, dpi=180)
    plt.close(fig)
    saved[p1.name] = str(p1)

    # Figure 2: Primary Brier Score and ECE_uniform_10 across all 10 primary experiments
    prim_sub = summary_df.loc[summary_df["split_mode"] == "primary"]
    x = np.arange(len(PRIMARY_EXPERIMENTS))
    w = 0.26
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.0))
    for col_name, ax, ylabel, title in (
        ("brier_score", axes[0], "Brier Score (Lower is Better)", "Test Brier Score Across Primary Experiments"),
        ("ece_uniform_10", axes[1], "ECE (10 Uniform Bins, Lower is Better)", "Expected Calibration Error Across Primary Experiments"),
    ):
        for i, fam in enumerate(MODEL_FAMILIES):
            s = prim_sub.loc[prim_sub["model_family"] == fam].set_index("experiment_id").loc[list(PRIMARY_EXPERIMENTS)]
            ax.bar(x + (i - 1) * w, s[col_name], width=w, color=palette[fam], label=MODEL_DISPLAY_NAMES[fam])
        ax.set_xticks(x)
        ax.set_xticklabels(PRIMARY_EXPERIMENTS)
        ax.set_xlabel("Experiment")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        ax.legend(fontsize=8.5)
    fig.suptitle("Cost-Weighted Winners (D0/A0/A/C-S2) Inflate Brier & ECE While Preserving Ranking", fontsize=12)
    fig.tight_layout()
    p2 = figures_dir / "cal_fig2_brier_ece_summary.png"
    fig.savefig(p2, dpi=180)
    plt.close(fig)
    saved[p2.name] = str(p2)

    # Figure 3: C-S2 Anomaly Investigation
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0))
    axes[0].plot([0, 1], [0, 1], "k--", linewidth=1.0, label="Perfect Calibration")
    for fam in MODEL_FAMILIES:
        yt, yp = cs2_preds[fam]
        pt_u, pp_u = calibration_curve(yt, yp, n_bins=10, strategy="uniform")
        brier_val = float(brier_score_loss(yt, yp, pos_label=1))
        axes[0].plot(pp_u, pt_u, marker="o", linewidth=2.0, color=palette[fam], label=f"{MODEL_DISPLAY_NAMES[fam]} (Brier={brier_val:.4f})")
    axes[0].set_title("Primary C-S2: Reliability Curve Comparison (10 Uniform Bins)")
    axes[0].set_xlabel("Mean Predicted Probability")
    axes[0].set_ylabel("Observed Positive Fraction")
    axes[0].set_xlim(0, 1.0)
    axes[0].set_ylim(0, 1.0)
    axes[0].grid(True, linestyle=":", alpha=0.5)
    axes[0].legend(fontsize=8.5)

    for c in cs2_info["all_8_val_configs"]:
        is_bal = c["scale_pos_weight_mode"] == "train_ratio"
        is_sel = c["config_id"] == cs2_info["selected_config_id"]
        clr = "#d95f02" if is_bal else "#2b5c8f"
        marker = "*" if is_sel else ("^" if is_bal else "o")
        size = 180 if is_sel else 75
        axes[1].scatter(c["val_brier"], c["val_pr_auc"], color=clr, marker=marker, s=size)
    axes[1].scatter([], [], color="#2b5c8f", marker="o", s=70, label="Unweighted (scale_pos_weight=1.0)")
    axes[1].scatter([], [], color="#d95f02", marker="^", s=70, label="Balanced (scale_pos_weight=6.1845)")
    axes[1].scatter([], [], color="#d95f02", marker="*", s=140, label="Selected on Val PR-AUC (+0.00046)")
    axes[1].set_title("C-S2 XGBoost Validation Configs: PR-AUC vs. Brier Trade-off")
    axes[1].set_xlabel("Validation Brier Score")
    axes[1].set_ylabel("Validation PR-AUC")
    axes[1].grid(True, linestyle=":", alpha=0.5)
    axes[1].legend(loc="lower right", fontsize=8.5)

    fig.tight_layout()
    p3 = figures_dir / "cal_fig3_cs2_anomaly_diagnostic.png"
    fig.savefig(p3, dpi=180)
    plt.close(fig)
    saved[p3.name] = str(p3)

    # Figure 4: Intercept-at-Slope-1 vs Calibration Slope across 30 primary runs
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    for fam in MODEL_FAMILIES:
        s = prim_sub.loc[prim_sub["model_family"] == fam]
        ax.scatter(s["calibration_slope"], s["calibration_intercept_at_slope1"], color=palette[fam], s=75, label=MODEL_DISPLAY_NAMES[fam], alpha=0.9)
        for _, r in s.iterrows():
            if r["calibration_intercept_at_slope1"] < -0.5 or r["experiment_id"] == "C":
                ax.annotate(f"{r['experiment_id']}", (r["calibration_slope"] + 0.008, r["calibration_intercept_at_slope1"] + 0.03), fontsize=8)
    ax.axvline(1.0, color="#444444", linestyle="--", linewidth=1.0, label="Ideal Slope = 1.0")
    ax.axhline(0.0, color="#444444", linestyle=":", linewidth=1.0, label="Ideal Intercept = 0.0")
    ax.set_xlabel("Calibration Slope (Logit Scale)")
    ax.set_ylabel("Calibration Intercept at Slope = 1")
    ax.set_title("Primary Runs: Calibration Slope vs. Intercept (Cost-Weighted Shifts Intercept to ~ -1.8)")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    p4 = figures_dir / "cal_fig4_calibration_slope_intercept.png"
    fig.savefig(p4, dpi=180)
    plt.close(fig)
    saved[p4.name] = str(p4)

    return saved


def run_calibration_analysis(
    artifacts_dir: Path = DEFAULT_PHASE3_ARTIFACTS_DIR,
    output_dir: Path = DEFAULT_CALIBRATION_OUTPUT_DIR,
    n_bins: int = DEFAULT_N_BINS,
    generate_plots: bool = True,
) -> dict[str, Any]:
    """Execute complete Phase 3 Step 6 calibration diagnostics across primary & dedup runs."""
    plan = [
        *[("primary", e) for e in PRIMARY_EXPERIMENTS],
        *[("dedup", e) for e in DEDUP_EXPERIMENTS],
    ]
    summary_rows: list[dict[str, Any]] = []
    bin_tables: list[pd.DataFrame] = []
    input_hashes: dict[str, str] = {}

    prim_c_preds: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    cs2_preds: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    prim_ref_ids: np.ndarray | None = None
    prim_ref_y: np.ndarray | None = None

    for fam in MODEL_FAMILIES:
        man_path = artifacts_dir / fam / "summary" / "run_manifest.json"
        input_hashes[f"{fam}/run_manifest.json"] = compute_file_sha256(man_path)

        for mode, exp_id in plan:
            exp_dir = artifacts_dir / fam / mode / exp_id
            pred_path = exp_dir / "test_predictions.csv"
            sum_path = exp_dir / "run_summary.json"
            run_sum = json.loads(sum_path.read_text(encoding="utf-8"))
            preds = pd.read_csv(pred_path)

            id_col = DEDUP_ROW_ID_COL if mode == "dedup" else ROW_ID_COL
            yt = preds["y_true"].to_numpy(dtype=np.int64)
            yp = preds["y_prob"].to_numpy(dtype=np.float64)

            if mode == "primary":
                rids = preds[id_col].to_numpy(dtype=np.int64)
                if prim_ref_ids is None:
                    prim_ref_ids = rids
                    prim_ref_y = yt
                else:
                    assert np.array_equal(rids, prim_ref_ids), f"Alignment error in {fam}/{mode}/{exp_id}"
                    assert np.array_equal(yt, prim_ref_y), f"Target error in {fam}/{mode}/{exp_id}"

            if mode == "primary" and exp_id == "C":
                prim_c_preds[fam] = (yt, yp)
            if mode == "primary" and exp_id == "C-S2":
                cs2_preds[fam] = (yt, yp)

            cal_metrics, bins_df = evaluate_probability_calibration(yt, yp, n_bins=n_bins)
            assert abs(cal_metrics["brier_score"] - float(run_sum["test_metrics"]["brier_score"])) < 1e-12

            cfg = run_sum["selected_configuration"]
            if fam == "xgboost":
                weighting_policy = cfg["scale_pos_weight_mode"]
            else:
                weighting_policy = str(cfg["class_weight"])

            summary_rows.append({
                "split_mode": mode,
                "experiment_id": exp_id,
                "model_family": fam,
                "selected_config": cfg["config_id"],
                "weighting_policy": weighting_policy,
                **cal_metrics,
            })

            bins_df.insert(0, "model_family", fam)
            bins_df.insert(0, "experiment_id", exp_id)
            bins_df.insert(0, "split_mode", mode)
            bin_tables.append(bins_df)
            input_hashes[f"{fam}/{mode}/{exp_id}/test_predictions.csv"] = compute_file_sha256(pred_path)

    summary_df = pd.DataFrame(summary_rows)
    all_bins_df = pd.concat(bin_tables, ignore_index=True)
    cs2_info = investigate_cs2_xgboost_anomaly(artifacts_dir=artifacts_dir)

    output_dir.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(output_dir / "calibration_summary.csv", index=False)
    all_bins_df.to_csv(output_dir / "calibration_bins.csv", index=False)
    (output_dir / "cs2_anomaly_investigation.json").write_text(
        json.dumps(cs2_info, indent=2), encoding="utf-8"
    )

    figures: dict[str, str] = {}
    if generate_plots:
        figures = _generate_calibration_figures(
            summary_df=summary_df,
            cs2_info=cs2_info,
            prim_c_preds=prim_c_preds,
            cs2_preds=cs2_preds,
            figures_dir=output_dir / "figures",
        )

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_reference": "reports/phase3_modeling_protocol.md",
        "post_hoc_calibration_applied": False,
        "post_hoc_calibration_note": (
            "Approved protocol does not authorize post-hoc Platt/Isotonic recalibration; "
            "original full-precision probabilities evaluated unchanged."
        ),
        "n_bins": n_bins,
        "prob_clip_eps": PROB_EPS,
        "runs_evaluated": len(summary_df),
        "environment": {
            "python_version": platform.python_version(),
            "numpy_version": np.__version__,
            "pandas_version": pd.__version__,
            "scipy_version": scipy.__version__,
            "scikit_learn_version": sklearn.__version__,
            "matplotlib_version": matplotlib.__version__,
        },
        "input_artifact_hashes": input_hashes,
        "generated_figures": figures,
    }
    (output_dir / "calibration_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for Phase 3 Step 6 calibration analysis."""
    parser = argparse.ArgumentParser(description="Run Phase 3 Step 6 probability calibration audit.")
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_PHASE3_ARTIFACTS_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_CALIBRATION_OUTPUT_DIR)
    parser.add_argument("--n-bins", type=int, default=DEFAULT_N_BINS)
    parser.add_argument("--no-plots", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    manifest = run_calibration_analysis(
        artifacts_dir=args.artifacts_dir,
        output_dir=args.output_dir,
        n_bins=args.n_bins,
        generate_plots=not args.no_plots,
    )
    print(f"Completed Phase 3 Step 6 calibration audit across {manifest['runs_evaluated']} runs.")
    print(f"Outputs written to: {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
