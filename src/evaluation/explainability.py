"""Phase 3, Step 6: Reproducible SHAP global and local explainability analysis.

Explains saved Phase 3 models using mathematically matched SHAP explainers
without retraining any model or modifying original artifacts:

- XGBoost: ``shap.TreeExplainer(..., model_output='raw')`` (log-odds scale)
- Random Forest: ``shap.TreeExplainer(..., model_output='probability')`` (probability scale)
- Logistic Regression: ``shap.LinearExplainer`` with explicit parent-feature mapping
  over transformed one-hot ordinal indicators (log-odds scale)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import shap
import sklearn
import xgboost as xgb
from scipy.stats import spearmanr

from src.data.feature_groups import (
    DEMOGRAPHIC_FEATURES,
    HEALTH_FEATURES,
    LIFESTYLE_FEATURES,
    RANDOM_SEED,
    ROW_ID_COL,
    TARGET_COL,
    get_experiment_features,
)
from src.data.prepare_datasets import DEFAULT_PROCESSED_DIR
from src.data.validation import compute_file_sha256
from src.evaluation.model_comparison import DEFAULT_PHASE3_ARTIFACTS_DIR, MODEL_DISPLAY_NAMES

DEFAULT_EXPLAINABILITY_OUTPUT_DIR = DEFAULT_PHASE3_ARTIFACTS_DIR / "explainability"
DEFAULT_BACKGROUND_SIZE = 100
DEFAULT_EXPLAIN_SIZE_FAST = 1000
DEFAULT_EXPLAIN_SIZE_RF = 250

EXPLAINABILITY_TARGETS: tuple[tuple[str, str, str], ...] = (
    ("xgboost", "primary", "A"),
    ("xgboost", "primary", "B"),
    ("xgboost", "primary", "C"),
    ("xgboost", "primary", "B-S1"),
    ("xgboost", "primary", "C-S1"),
    ("xgboost", "primary", "B-S2"),
    ("xgboost", "primary", "C-S2"),
    ("random_forest", "primary", "A"),
    ("random_forest", "primary", "B"),
    ("random_forest", "primary", "C"),
    ("logistic_regression", "primary", "A"),
    ("logistic_regression", "primary", "B"),
    ("logistic_regression", "primary", "C"),
)


def feature_domain_group(feature_name: str) -> str:
    """Return exact research domain block ('L', 'H', or 'D') for a raw feature."""
    if feature_name in LIFESTYLE_FEATURES:
        return "L"
    if feature_name in HEALTH_FEATURES:
        return "H"
    if feature_name in DEMOGRAPHIC_FEATURES:
        return "D"
    raise ValueError(f"Unknown feature '{feature_name}' not in L, H, or D.")


def sample_stratified_rows(
    df: pd.DataFrame,
    n_samples: int,
    target_col: str = TARGET_COL,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Deterministically draw a stratified subsample preserving class proportions."""
    if n_samples <= 0:
        raise ValueError(f"n_samples must be positive; got {n_samples}.")
    if n_samples >= len(df):
        return df.copy().reset_index(drop=True)

    yt = df[target_col].to_numpy(dtype=np.int64)
    pos_pos = np.flatnonzero(yt == 1)
    neg_pos = np.flatnonzero(yt == 0)
    if len(pos_pos) == 0 or len(neg_pos) == 0:
        raise ValueError("Stratified sampling requires both classes 0 and 1.")

    n_pos = max(1, min(len(pos_pos), round(n_samples * (len(pos_pos) / len(df)))))
    n_neg = min(len(neg_pos), n_samples - n_pos)
    if n_neg <= 0:
        n_neg = 1
        n_pos = n_samples - 1

    rng = np.random.default_rng(seed)
    chosen_pos = np.sort(rng.choice(pos_pos, size=n_pos, replace=False))
    chosen_neg = np.sort(rng.choice(neg_pos, size=n_neg, replace=False))
    combined = np.sort(np.concatenate([chosen_neg, chosen_pos]))
    return df.iloc[combined].copy().reset_index(drop=True)


def map_transformed_to_parent_features(
    transformed_names: Sequence[str],
    parent_features: Sequence[str],
) -> dict[str, list[int]]:
    """Map preprocessor output column indices cleanly back to original research features.

    Raises ``ValueError`` if any transformed column cannot be matched uniquely to one
    parent feature or if any parent feature has zero matched columns.
    """
    parent_set = set(parent_features)
    mapping: dict[str, list[int]] = {f: [] for f in parent_features}

    for idx, tname in enumerate(transformed_names):
        if tname in parent_set:
            mapping[tname].append(idx)
        else:
            matches = [p for p in parent_features if tname.startswith(f"{p}_")]
            if len(matches) != 1:
                raise ValueError(
                    f"Ambiguous or unmapped transformed feature '{tname}' against {list(parent_features)}."
                )
            mapping[matches[0]].append(idx)

    for p, idxs in mapping.items():
        if not idxs:
            raise ValueError(f"Parent feature '{p}' has no mapped transformed columns.")
    return mapping


def aggregate_transformed_shap_to_parent(
    shap_transformed: np.ndarray,
    transformed_names: Sequence[str],
    parent_features: Sequence[str],
) -> np.ndarray:
    """Sum signed SHAP contributions per observation across each parent feature's columns.

    Summing signed contributions before taking absolute values preserves exact local
    and global SHAP additivity: ``base + sum_parent(phi_parent) == model_output``.
    """
    mapping = map_transformed_to_parent_features(transformed_names, parent_features)
    out = np.empty((shap_transformed.shape[0], len(parent_features)), dtype=np.float64)
    for col_idx, p_name in enumerate(parent_features):
        src_idxs = mapping[p_name]
        out[:, col_idx] = np.sum(shap_transformed[:, src_idxs], axis=1)
    return out


def compute_shap_for_pipeline(
    pipeline: Any,
    model_family: str,
    features: Sequence[str],
    X_bg_raw: pd.DataFrame,
    X_ex_raw: pd.DataFrame,
) -> dict[str, Any]:
    """Compute exact SHAP explanations + additivity verification for one saved Pipeline."""
    prep = pipeline.named_steps["preprocessor"]
    model = pipeline.named_steps["model"]

    # Ensure exact feature alignment matches trained preprocessor
    expected_in = list(prep.feature_names_in_)
    if expected_in != list(features):
        raise ValueError(f"Feature list mismatch: pipeline expects {expected_in}, got {list(features)}.")

    Xt_bg = np.asarray(prep.transform(X_bg_raw[expected_in]), dtype=np.float64)
    Xt_ex = np.asarray(prep.transform(X_ex_raw[expected_in]), dtype=np.float64)
    transformed_names = [str(x) for x in prep.get_feature_names_out()]

    if model_family == "xgboost":
        explainer = shap.TreeExplainer(
            model, data=Xt_bg, feature_perturbation="interventional", model_output="raw"
        )
        sv_raw = np.asarray(explainer.shap_values(Xt_ex), dtype=np.float64)
        base_val = float(np.asarray(explainer.expected_value).reshape(-1)[0])
        model_outputs = np.asarray(model.predict(Xt_ex, output_margin=True), dtype=np.float64)
        output_scale = "log_odds_raw"
        explainer_name = "TreeExplainer(interventional, model_output='raw')"
        sv_parent = aggregate_transformed_shap_to_parent(sv_raw, transformed_names, expected_in)
    elif model_family == "random_forest":
        explainer = shap.TreeExplainer(
            model, data=Xt_bg, feature_perturbation="interventional", model_output="probability"
        )
        sv_raw_all = np.asarray(explainer.shap_values(Xt_ex), dtype=np.float64)
        if sv_raw_all.ndim == 3:
            sv_raw = sv_raw_all[:, :, 1]
        else:
            sv_raw = sv_raw_all
        exp_arr = np.asarray(explainer.expected_value, dtype=np.float64).reshape(-1)
        base_val = float(exp_arr[1] if len(exp_arr) > 1 else exp_arr[0])
        model_outputs = np.asarray(model.predict_proba(Xt_ex)[:, 1], dtype=np.float64)
        output_scale = "probability"
        explainer_name = "TreeExplainer(interventional, model_output='probability', class=1)"
        sv_parent = aggregate_transformed_shap_to_parent(sv_raw, transformed_names, expected_in)
    elif model_family == "logistic_regression":
        masker = shap.maskers.Independent(Xt_bg, max_samples=len(Xt_bg))
        explainer = shap.LinearExplainer(model, masker)
        sv_raw = np.asarray(explainer.shap_values(Xt_ex), dtype=np.float64)
        base_val = float(np.asarray(explainer.expected_value).reshape(-1)[0])
        model_outputs = np.asarray(model.decision_function(Xt_ex), dtype=np.float64)
        output_scale = "log_odds_decision_function"
        explainer_name = "LinearExplainer(maskers.Independent)"
        sv_parent = aggregate_transformed_shap_to_parent(sv_raw, transformed_names, expected_in)
    else:
        raise ValueError(f"Unsupported model_family '{model_family}'.")

    recon_transformed = base_val + np.sum(sv_raw, axis=1)
    recon_parent = base_val + np.sum(sv_parent, axis=1)
    max_add_err_transformed = float(np.max(np.abs(recon_transformed - model_outputs)))
    max_add_err_parent = float(np.max(np.abs(recon_parent - model_outputs)))

    return {
        "explainer": explainer_name,
        "output_scale": output_scale,
        "base_value": base_val,
        "features": expected_in,
        "transformed_names": transformed_names,
        "shap_transformed": sv_raw,
        "shap_parent": sv_parent,
        "model_outputs": model_outputs,
        "max_additivity_error_transformed": max_add_err_transformed,
        "max_additivity_error_parent": max_add_err_parent,
    }


def select_representative_local_rows(
    preds_df: pd.DataFrame,
    threshold_col: str = "y_pred_tau_f1",
) -> dict[str, int]:
    """Deterministically select median-probability row_id for TP, TN, FP, and FN."""
    yt = preds_df["y_true"].to_numpy(dtype=np.int64)
    yp_bin = preds_df[threshold_col].to_numpy(dtype=np.int64)
    masks = {
        "TP": (yt == 1) & (yp_bin == 1),
        "TN": (yt == 0) & (yp_bin == 0),
        "FP": (yt == 0) & (yp_bin == 1),
        "FN": (yt == 1) & (yp_bin == 0),
    }
    selected: dict[str, int] = {}
    for outcome, mask in masks.items():
        sub = preds_df.loc[mask].sort_values(["y_prob", ROW_ID_COL], kind="mergesort")
        if sub.empty:
            raise ValueError(f"No rows available for local outcome category '{outcome}'.")
        mid_row = sub.iloc[len(sub) // 2]
        selected[outcome] = int(mid_row[ROW_ID_COL])
    return selected


def _generate_explainability_figures(
    xgb_c_bundle: dict[str, Any],
    xgb_c_ex_raw: pd.DataFrame,
    global_df: pd.DataFrame,
    lr_trans_df: pd.DataFrame,
    group_df: pd.DataFrame,
    local_bundles: dict[str, dict[str, Any]],
    local_raw_rows: pd.DataFrame,
    local_meta_rows: list[dict[str, Any]],
    figures_dir: Path,
) -> dict[str, str]:
    """Generate global beeswarm/bar/group/dependence and local waterfall plots."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "figure.dpi": 150})
    saved: dict[str, str] = {}

    # 1. XGBoost Primary C SHAP Beeswarm
    fig = plt.figure(figsize=(10.0, 7.6))
    exp_xgb = shap.Explanation(
        values=xgb_c_bundle["shap_parent"],
        base_values=np.full(len(xgb_c_ex_raw), xgb_c_bundle["base_value"]),
        data=xgb_c_ex_raw[xgb_c_bundle["features"]].to_numpy(),
        feature_names=xgb_c_bundle["features"],
    )
    shap.plots.beeswarm(exp_xgb, max_display=21, show=False)
    plt.title(
        f"XGBoost Primary C: SHAP Summary (Log-Odds Scale, n={len(xgb_c_ex_raw)} Test Rows)",
        fontsize=12,
    )
    plt.tight_layout()
    p1 = figures_dir / "exp_fig1_xgb_c_beeswarm.png"
    plt.savefig(p1, dpi=180, bbox_inches="tight")
    plt.close("all")
    saved[p1.name] = str(p1)

    # 2. Global Relative Importance Comparison across LR, RF, XGB on Primary C + top LR One-Hot
    fig, axes = plt.subplots(1, 2, figsize=(15.0, 7.0))
    sub_c = global_df.loc[global_df["experiment_id"] == "C"]
    order_feats = (
        sub_c.loc[sub_c["model_family"] == "xgboost"]
        .sort_values("share_pct", ascending=True)["feature"]
        .tolist()
    )
    y_pos = np.arange(len(order_feats))
    h = 0.27
    palette = {
        "logistic_regression": "#2b5c8f",
        "random_forest": "#2e8b57",
        "xgboost": "#d95f02",
    }
    for i, fam in enumerate(("logistic_regression", "random_forest", "xgboost")):
        s = sub_c.loc[sub_c["model_family"] == fam].set_index("feature").loc[order_feats]
        axes[0].barh(y_pos + (i - 1) * h, s["share_pct"], height=h, color=palette[fam], label=MODEL_DISPLAY_NAMES[fam])
    axes[0].set_yticks(y_pos)
    axes[0].set_yticklabels(order_feats, fontsize=9)
    axes[0].set_xlabel("Share of Total Mean |SHAP| (%)  [Normalized Within Output Scale]")
    axes[0].set_title("Primary C: Cross-Model Normalized Feature Attribution Share")
    axes[0].grid(axis="x", linestyle=":", alpha=0.5)
    axes[0].legend(loc="lower right", fontsize=8.5)

    lr_c = lr_trans_df.loc[lr_trans_df["experiment_id"] == "C"].sort_values("mean_abs_shap", ascending=False).head(15).iloc[::-1]
    axes[1].barh(np.arange(len(lr_c)), lr_c["mean_abs_shap"], color="#2b5c8f", alpha=0.9)
    axes[1].set_yticks(np.arange(len(lr_c)))
    axes[1].set_yticklabels(lr_c["transformed_feature"], fontsize=9)
    axes[1].set_xlabel("Mean |SHAP| (Log-Odds Scale)")
    axes[1].set_title("Logistic Regression Primary C: Top 15 Transformed (One-Hot) Features")
    axes[1].grid(axis="x", linestyle=":", alpha=0.5)
    fig.tight_layout()
    p2 = figures_dir / "exp_fig2_global_importance_bars.png"
    fig.savefig(p2, dpi=180)
    plt.close(fig)
    saved[p2.name] = str(p2)

    # 3. Feature-Group (L, H, D) attribution shares across A, B, C and S1/S2
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.2), sharey=True)
    # Left: C across 3 models, B across 3 models, A across 3 models
    c_runs = group_df.loc[group_df["experiment_id"].isin(["A", "B", "C"])].copy()
    labels_left = []
    l_vals, h_vals, d_vals = [], [], []
    for exp_id in ("A", "B", "C"):
        for fam in ("logistic_regression", "random_forest", "xgboost"):
            s = c_runs.loc[(c_runs["experiment_id"] == exp_id) & (c_runs["model_family"] == fam)].set_index("domain_group")
            labels_left.append(f"{exp_id}-{fam[:3].upper()}")
            l_vals.append(float(s.loc["L", "group_share_pct"]) if "L" in s.index else 0.0)
            h_vals.append(float(s.loc["H", "group_share_pct"]) if "H" in s.index else 0.0)
            d_vals.append(float(s.loc["D", "group_share_pct"]) if "D" in s.index else 0.0)
    xl = np.arange(len(labels_left))
    axes[0].bar(xl, h_vals, color="#d95f02", label="Health Indicators (H)")
    axes[0].bar(xl, d_vals, bottom=h_vals, color="#7570b3", label="Demographics (D)")
    axes[0].bar(xl, l_vals, bottom=np.array(h_vals) + np.array(d_vals), color="#1b9e77", label="Lifestyle (L)")
    axes[0].set_xticks(xl)
    axes[0].set_xticklabels(labels_left, rotation=30, ha="right", fontsize=8.5)
    axes[0].set_ylabel("Share of Total Mean |SHAP| (%)")
    axes[0].set_title("Feature-Group Attribution Share Across A, B, C")
    axes[0].legend(loc="lower right", fontsize=8)

    # Right: XGBoost ablation across C, C-S1, C-S2, B, B-S1, B-S2
    xgb_g = group_df.loc[group_df["model_family"] == "xgboost"]
    ab_exps = ("C", "C-S1", "C-S2", "B", "B-S1", "B-S2", "A")
    xr = np.arange(len(ab_exps))
    l2, h2, d2 = [], [], []
    for exp_id in ab_exps:
        s = xgb_g.loc[xgb_g["experiment_id"] == exp_id].set_index("domain_group")
        l2.append(float(s.loc["L", "group_share_pct"]) if "L" in s.index else 0.0)
        h2.append(float(s.loc["H", "group_share_pct"]) if "H" in s.index else 0.0)
        d2.append(float(s.loc["D", "group_share_pct"]) if "D" in s.index else 0.0)
    axes[1].bar(xr, h2, color="#d95f02", label="H")
    axes[1].bar(xr, d2, bottom=h2, color="#7570b3", label="D")
    axes[1].bar(xr, l2, bottom=np.array(h2) + np.array(d2), color="#1b9e77", label="L")
    axes[1].set_xticks(xr)
    axes[1].set_xticklabels(ab_exps, fontsize=9)
    axes[1].set_title("XGBoost Attribution Redistribution Under S1/S2 Exclusions")
    fig.tight_layout()
    p3 = figures_dir / "exp_fig3_feature_group_shares.png"
    fig.savefig(p3, dpi=180)
    plt.close(fig)
    saved[p3.name] = str(p3)

    # 4. SHAP Dependence plots for top 4 XGBoost Primary C features
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 9.2))
    dep_feats = ["GenHlth", "BMI", "Age", "HighBP"]
    feat_list = xgb_c_bundle["features"]
    for ax, fname in zip(axes.flat, dep_feats):
        f_idx = feat_list.index(fname)
        x_vals = xgb_c_ex_raw[fname].to_numpy(dtype=np.float64)
        s_vals = xgb_c_bundle["shap_parent"][:, f_idx]
        # Tiny deterministic jitter on discrete codes for visual readability
        rng = np.random.default_rng(RANDOM_SEED)
        x_plot = x_vals if fname == "BMI" else x_vals + rng.uniform(-0.18, 0.18, size=len(x_vals))
        ax.scatter(x_plot, s_vals, s=14, alpha=0.55, color="#d95f02", edgecolors="none")
        ax.axhline(0.0, color="#333333", linestyle="--", linewidth=0.9)
        ax.set_xlabel(f"{fname} (Survey Value)")
        ax.set_ylabel("SHAP Value (Log-Odds)")
        ax.set_title(f"XGBoost Primary C: {fname} SHAP Dependence (Predictive Association)")
        ax.grid(True, linestyle=":", alpha=0.45)
    fig.suptitle("Selected Feature SHAP Dependence (Model Usage, Not Causal Effects)", fontsize=12)
    fig.tight_layout()
    p4 = figures_dir / "exp_fig4_xgb_c_dependence.png"
    fig.savefig(p4, dpi=180)
    plt.close(fig)
    saved[p4.name] = str(p4)

    # 5. Four local waterfall plots on XGBoost Primary C (TP, TN, FP, FN)
    xgb_local = local_bundles["xgboost"]
    for idx_row, meta in enumerate(local_meta_rows):
        outcome = meta["outcome"]
        rid = meta["row_id"]
        fig = plt.figure(figsize=(9.5, 6.2))
        row_exp = shap.Explanation(
            values=xgb_local["shap_parent"][idx_row],
            base_values=xgb_local["base_value"],
            data=local_raw_rows.iloc[idx_row][xgb_local["features"]].to_numpy(),
            feature_names=xgb_local["features"],
        )
        shap.plots.waterfall(row_exp, max_display=12, show=False)
        plt.title(
            f"Research Dataset Obs row_id={rid} ({outcome}) | "
            f"y_true={meta['y_true']}, p_hat={meta['xgb_y_prob']:.4f} (tau_F1=0.23)",
            fontsize=11,
        )
        plt.tight_layout()
        fname = f"local_fig{idx_row + 1}_{outcome.lower()}.png"
        out_p = figures_dir / fname
        plt.savefig(out_p, dpi=180, bbox_inches="tight")
        plt.close("all")
        saved[fname] = str(out_p)

    return saved


def run_explainability_analysis(
    artifacts_dir: Path = DEFAULT_PHASE3_ARTIFACTS_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    output_dir: Path = DEFAULT_EXPLAINABILITY_OUTPUT_DIR,
    background_size: int = DEFAULT_BACKGROUND_SIZE,
    explain_size_fast: int = DEFAULT_EXPLAIN_SIZE_FAST,
    explain_size_rf: int = DEFAULT_EXPLAIN_SIZE_RF,
    seed: int = RANDOM_SEED,
    generate_plots: bool = True,
) -> dict[str, Any]:
    """Execute complete Phase 3 Step 6 SHAP global, local, and stability analysis."""
    train_df = pd.read_csv(processed_dir / "primary" / "train.csv")
    test_df = pd.read_csv(processed_dir / "primary" / "test.csv")

    bg_df = sample_stratified_rows(train_df, n_samples=background_size, target_col=TARGET_COL, seed=seed)
    ex_fast_df = sample_stratified_rows(test_df, n_samples=explain_size_fast, target_col=TARGET_COL, seed=seed)
    ex_rf_df = sample_stratified_rows(test_df, n_samples=explain_size_rf, target_col=TARGET_COL, seed=seed)

    global_rows: list[dict[str, Any]] = []
    lr_trans_rows: list[dict[str, Any]] = []
    group_rows: list[dict[str, Any]] = []
    run_records_meta: list[dict[str, Any]] = []
    input_hashes: dict[str, str] = {}

    primary_c_bundles: dict[str, dict[str, Any]] = {}
    loaded_primary_c_pipes: dict[str, Any] = {}

    for fam, mode, exp_id in EXPLAINABILITY_TARGETS:
        exp_dir = artifacts_dir / fam / mode / exp_id
        model_path = exp_dir / "model.joblib"
        sum_path = exp_dir / "run_summary.json"
        run_sum = json.loads(sum_path.read_text(encoding="utf-8"))
        pipeline = joblib.load(model_path)

        features = get_experiment_features(exp_id)
        ex_df = ex_rf_df if fam == "random_forest" else ex_fast_df

        input_hashes[f"{fam}/{mode}/{exp_id}/model.joblib"] = compute_file_sha256(model_path)
        input_hashes[f"{fam}/{mode}/{exp_id}/run_summary.json"] = compute_file_sha256(sum_path)

        bundle = compute_shap_for_pipeline(
            pipeline=pipeline,
            model_family=fam,
            features=features,
            X_bg_raw=bg_df,
            X_ex_raw=ex_df,
        )

        if mode == "primary" and exp_id == "C":
            primary_c_bundles[fam] = bundle
            loaded_primary_c_pipes[fam] = pipeline

        sv_parent = bundle["shap_parent"]
        abs_mean = np.mean(np.abs(sv_parent), axis=0)
        abs_std = np.std(np.abs(sv_parent), axis=0, ddof=1)
        signed_mean = np.mean(sv_parent, axis=0)
        total_abs = float(np.sum(abs_mean))

        order_desc = np.argsort(-abs_mean, kind="mergesort")
        rank_map = {int(f_idx): r + 1 for r, f_idx in enumerate(order_desc)}

        for f_idx, fname in enumerate(bundle["features"]):
            x_vals = ex_df[fname].to_numpy(dtype=np.float64)
            if len(np.unique(x_vals)) > 1 and np.std(sv_parent[:, f_idx]) > 0.0:
                rho = float(spearmanr(x_vals, sv_parent[:, f_idx]).statistic)
            else:
                rho = 0.0
            global_rows.append({
                "model_family": fam,
                "split_mode": mode,
                "experiment_id": exp_id,
                "output_scale": bundle["output_scale"],
                "feature": fname,
                "domain_group": feature_domain_group(fname),
                "mean_abs_shap": float(abs_mean[f_idx]),
                "std_abs_shap": float(abs_std[f_idx]),
                "mean_signed_shap": float(signed_mean[f_idx]),
                "share_pct": float(abs_mean[f_idx] / total_abs * 100.0) if total_abs > 0.0 else 0.0,
                "rank": rank_map[f_idx],
                "spearman_feature_shap": rho,
            })

        # Domain group totals (L, H, D)
        for grp in ("L", "H", "D"):
            grp_idxs = [i for i, f in enumerate(bundle["features"]) if feature_domain_group(f) == grp]
            if grp_idxs:
                grp_sum = float(np.sum(abs_mean[grp_idxs]))
                group_rows.append({
                    "model_family": fam,
                    "split_mode": mode,
                    "experiment_id": exp_id,
                    "output_scale": bundle["output_scale"],
                    "domain_group": grp,
                    "n_features_in_group": len(grp_idxs),
                    "group_mean_abs_shap_sum": grp_sum,
                    "group_share_pct": float(grp_sum / total_abs * 100.0) if total_abs > 0.0 else 0.0,
                })

        if fam == "logistic_regression":
            sv_tr = bundle["shap_transformed"]
            tr_abs = np.mean(np.abs(sv_tr), axis=0)
            tr_signed = np.mean(sv_tr, axis=0)
            tr_tot = float(np.sum(tr_abs))
            parent_map = map_transformed_to_parent_features(bundle["transformed_names"], bundle["features"])
            idx_to_parent = {i: p for p, idxs in parent_map.items() for i in idxs}
            for j, tname in enumerate(bundle["transformed_names"]):
                p_name = idx_to_parent[j]
                lr_trans_rows.append({
                    "experiment_id": exp_id,
                    "transformed_feature": tname,
                    "parent_feature": p_name,
                    "domain_group": feature_domain_group(p_name),
                    "mean_abs_shap": float(tr_abs[j]),
                    "mean_signed_shap": float(tr_signed[j]),
                    "share_pct_transformed": float(tr_abs[j] / tr_tot * 100.0) if tr_tot > 0.0 else 0.0,
                })

        run_records_meta.append({
            "model_family": fam,
            "split_mode": mode,
            "experiment_id": exp_id,
            "selected_config_id": run_sum["selected_configuration"]["config_id"],
            "val_pr_auc": run_sum["val_metrics"]["pr_auc"],
            "explainer": bundle["explainer"],
            "output_scale": bundle["output_scale"],
            "base_value": bundle["base_value"],
            "n_background": len(bg_df),
            "n_explained": len(ex_df),
            "max_additivity_error_transformed": bundle["max_additivity_error_transformed"],
            "max_additivity_error_parent": bundle["max_additivity_error_parent"],
        })

    # Local explanations on Primary C (selected via XGBoost confusion outcomes)
    xgb_c_preds = pd.read_csv(artifacts_dir / "xgboost" / "primary" / "C" / "test_predictions.csv")
    lr_c_preds = pd.read_csv(artifacts_dir / "logistic_regression" / "primary" / "C" / "test_predictions.csv")
    rf_c_preds = pd.read_csv(artifacts_dir / "random_forest" / "primary" / "C" / "test_predictions.csv")

    selected_local_ids = select_representative_local_rows(xgb_c_preds, threshold_col="y_pred_tau_f1")
    ordered_outcomes = ("TP", "TN", "FP", "FN")
    ordered_rids = [selected_local_ids[k] for k in ordered_outcomes]

    test_indexed = test_df.set_index(ROW_ID_COL)
    local_raw_rows = test_indexed.loc[ordered_rids].reset_index()

    xgb_p_idx = xgb_c_preds.set_index(ROW_ID_COL)
    lr_p_idx = lr_c_preds.set_index(ROW_ID_COL)
    rf_p_idx = rf_c_preds.set_index(ROW_ID_COL)

    local_meta_rows: list[dict[str, Any]] = []
    for out_label, rid in zip(ordered_outcomes, ordered_rids):
        local_meta_rows.append({
            "outcome": out_label,
            "row_id": int(rid),
            "y_true": int(xgb_p_idx.loc[rid, "y_true"]),
            "xgb_y_prob": float(xgb_p_idx.loc[rid, "y_prob"]),
            "xgb_y_pred_tau_f1": int(xgb_p_idx.loc[rid, "y_pred_tau_f1"]),
            "xgb_y_pred_tau_screen": int(xgb_p_idx.loc[rid, "y_pred_tau_screen"]),
            "rf_y_prob": float(rf_p_idx.loc[rid, "y_prob"]),
            "lr_y_prob": float(lr_p_idx.loc[rid, "y_prob"]),
        })

    c_features = get_experiment_features("C")
    local_bundles: dict[str, dict[str, Any]] = {}
    local_shap_rows: list[dict[str, Any]] = []
    for fam in ("xgboost", "random_forest", "logistic_regression"):
        lb = compute_shap_for_pipeline(
            pipeline=loaded_primary_c_pipes[fam],
            model_family=fam,
            features=c_features,
            X_bg_raw=bg_df,
            X_ex_raw=local_raw_rows,
        )
        local_bundles[fam] = lb
        for r_i, meta in enumerate(local_meta_rows):
            for f_i, fname in enumerate(lb["features"]):
                local_shap_rows.append({
                    "outcome_category": meta["outcome"],
                    "row_id": meta["row_id"],
                    "y_true": meta["y_true"],
                    "model_family": fam,
                    "output_scale": lb["output_scale"],
                    "base_value": lb["base_value"],
                    "model_output": float(lb["model_outputs"][r_i]),
                    "feature": fname,
                    "domain_group": feature_domain_group(fname),
                    "feature_value": float(local_raw_rows.iloc[r_i][fname]),
                    "shap_value": float(lb["shap_parent"][r_i, f_i]),
                    "abs_shap_value": float(abs(lb["shap_parent"][r_i, f_i])),
                })

    # Correlated predictor context on primary/train (C features)
    corr_mat = train_df[c_features].corr(method="spearman")
    corr_pairs: list[dict[str, Any]] = []
    for i in range(len(c_features)):
        for j in range(i + 1, len(c_features)):
            rho = float(corr_mat.iloc[i, j])
            if abs(rho) >= 0.25:
                corr_pairs.append({
                    "feature_1": c_features[i],
                    "group_1": feature_domain_group(c_features[i]),
                    "feature_2": c_features[j],
                    "group_2": feature_domain_group(c_features[j]),
                    "spearman_rho": rho,
                    "abs_rho": abs(rho),
                })
    corr_df = pd.DataFrame(corr_pairs).sort_values("abs_rho", ascending=False)

    global_df = pd.DataFrame(global_rows)
    lr_trans_df = pd.DataFrame(lr_trans_rows)
    group_df = pd.DataFrame(group_rows)
    local_df = pd.DataFrame(local_shap_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    global_df.to_csv(output_dir / "global_feature_importance.csv", index=False)
    lr_trans_df.to_csv(output_dir / "lr_transformed_feature_importance.csv", index=False)
    group_df.to_csv(output_dir / "feature_group_shap_summary.csv", index=False)
    local_df.to_csv(output_dir / "local_explanations_primary_c.csv", index=False)
    pd.DataFrame(local_meta_rows).to_csv(output_dir / "local_selected_observations.csv", index=False)
    corr_df.to_csv(output_dir / "feature_correlations_primary_c.csv", index=False)

    # Save compressed SHAP arrays for Primary C models cleanly
    np.savez_compressed(
        output_dir / "shap_values_primary_c.npz",
        features=np.array(c_features),
        explain_fast_row_ids=ex_fast_df[ROW_ID_COL].to_numpy(dtype=np.int64),
        explain_rf_row_ids=ex_rf_df[ROW_ID_COL].to_numpy(dtype=np.int64),
        xgb_shap=primary_c_bundles["xgboost"]["shap_parent"],
        xgb_base=np.array([primary_c_bundles["xgboost"]["base_value"]]),
        rf_shap=primary_c_bundles["random_forest"]["shap_parent"],
        rf_base=np.array([primary_c_bundles["random_forest"]["base_value"]]),
        lr_shap_parent=primary_c_bundles["logistic_regression"]["shap_parent"],
        lr_shap_transformed=primary_c_bundles["logistic_regression"]["shap_transformed"],
        lr_base=np.array([primary_c_bundles["logistic_regression"]["base_value"]]),
    )

    figures: dict[str, str] = {}
    if generate_plots:
        figures = _generate_explainability_figures(
            xgb_c_bundle=primary_c_bundles["xgboost"],
            xgb_c_ex_raw=ex_fast_df,
            global_df=global_df,
            lr_trans_df=lr_trans_df,
            group_df=group_df,
            local_bundles=local_bundles,
            local_raw_rows=local_raw_rows,
            local_meta_rows=local_meta_rows,
            figures_dir=output_dir / "figures",
        )

    bg_ids = bg_df[ROW_ID_COL].to_numpy(dtype=np.int64)
    ex_fast_ids = ex_fast_df[ROW_ID_COL].to_numpy(dtype=np.int64)
    ex_rf_ids = ex_rf_df[ROW_ID_COL].to_numpy(dtype=np.int64)

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_reference": "reports/phase3_modeling_protocol.md",
        "random_seed": seed,
        "sampling_strategy": {
            "background": f"Stratified sample from primary/train.csv (n={len(bg_df)}, seed={seed})",
            "explanation_xgb_and_lr": f"Stratified sample from primary/test.csv (n={len(ex_fast_df)}, seed={seed})",
            "explanation_rf": f"Stratified sample from primary/test.csv (n={len(ex_rf_df)}, seed={seed})",
            "background_row_ids_sha256": hashlib.sha256(bg_ids.tobytes()).hexdigest(),
            "explain_fast_row_ids_sha256": hashlib.sha256(ex_fast_ids.tobytes()).hexdigest(),
            "explain_rf_row_ids_sha256": hashlib.sha256(ex_rf_ids.tobytes()).hexdigest(),
        },
        "environment": {
            "python_version": platform.python_version(),
            "shap_version": shap.__version__,
            "xgboost_version": xgb.__version__,
            "scikit_learn_version": sklearn.__version__,
            "numpy_version": np.__version__,
            "pandas_version": pd.__version__,
            "scipy_version": scipy.__version__,
            "matplotlib_version": matplotlib.__version__,
        },
        "total_models_explained": len(run_records_meta),
        "model_runs": run_records_meta,
        "local_observations": local_meta_rows,
        "input_artifact_hashes": input_hashes,
        "generated_figures": figures,
    }
    (output_dir / "explainability_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for Phase 3 Step 6 explainability analysis."""
    parser = argparse.ArgumentParser(description="Run Phase 3 Step 6 SHAP explainability analysis.")
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_PHASE3_ARTIFACTS_DIR)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_EXPLAINABILITY_OUTPUT_DIR)
    parser.add_argument("--background-size", type=int, default=DEFAULT_BACKGROUND_SIZE)
    parser.add_argument("--explain-size-fast", type=int, default=DEFAULT_EXPLAIN_SIZE_FAST)
    parser.add_argument("--explain-size-rf", type=int, default=DEFAULT_EXPLAIN_SIZE_RF)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument("--no-plots", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    manifest = run_explainability_analysis(
        artifacts_dir=args.artifacts_dir,
        processed_dir=args.processed_dir,
        output_dir=args.output_dir,
        background_size=args.background_size,
        explain_size_fast=args.explain_size_fast,
        explain_size_rf=args.explain_size_rf,
        seed=args.seed,
        generate_plots=not args.no_plots,
    )
    print(
        f"Completed Phase 3 Step 6 SHAP analysis across {manifest['total_models_explained']} models "
        f"(SHAP {manifest['environment']['shap_version']})."
    )
    print(f"Outputs written to: {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
