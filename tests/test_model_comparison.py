"""Automated unit and integration tests for Phase 3 Step 5 (Model Comparison)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest, chi2
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from src.data.feature_groups import DEDUP_ROW_ID_COL, EXPERIMENTS, RANDOM_SEED, ROW_ID_COL, SOURCE_ROW_ID_COL
from src.evaluation.metrics import evaluate_all_metrics
from src.evaluation.model_comparison import (
    DEDUP_EXPERIMENTS,
    DEFAULT_OUTPUT_DIR,
    MODEL_FAMILIES,
    PRIMARY_EXPERIMENTS,
    SENSITIVITY_EXPERIMENTS,
    apply_holm_bonferroni,
    build_dedup_exploratory_specs,
    build_primary_confirmatory_specs,
    build_secondary_sensitivity_specs,
    compute_bootstrap_metric_replicates,
    compute_mcnemar_test,
    evaluate_paired_bootstrap_delta,
    generate_stratified_bootstrap_indices,
    load_and_verify_saved_runs,
    run_model_comparison,
)


def test_multiplicity_family_sizes_match_protocol() -> None:
    prim_specs = build_primary_confirmatory_specs()
    sec_specs = build_secondary_sensitivity_specs()
    dedup_specs = build_dedup_exploratory_specs()

    assert len(prim_specs) == 24
    assert sum(1 for s in prim_specs if s.family_group == "feature_group") == 15
    assert sum(1 for s in prim_specs if s.family_group == "model_family") == 9
    assert len(sec_specs) == 18
    assert len(dedup_specs) == 9
    # Own-signature sensitivity tracks are never evaluated as paired contrasts
    assert all(s.family_group != "own_signature_sensitivity" for s in prim_specs + sec_specs + dedup_specs)


def test_stratified_bootstrap_determinism_and_sklearn_equivalence() -> None:
    rng = np.random.default_rng(7)
    y_true = np.array([0] * 40 + [1] * 15, dtype=np.int64)
    y_prob = rng.uniform(0.05, 0.95, size=len(y_true))
    # Inject exact ties to verify tie-handling parity with sklearn
    y_prob[:5] = 0.25
    y_prob[40:43] = 0.70

    w1, d1 = generate_stratified_bootstrap_indices(y_true, n_bootstrap=25, seed=RANDOM_SEED)
    w2, d2 = generate_stratified_bootstrap_indices(y_true, n_bootstrap=25, seed=RANDOM_SEED)
    assert d1 == d2
    assert np.array_equal(w1, w2)
    assert w1.shape == (25, 55)

    # Every replicate preserves exact stratum sizes (40 neg, 15 pos)
    for b in range(25):
        assert w1[b, y_true == 0].sum() == 40
        assert w1[b, y_true == 1].sum() == 15

    pr_fast, roc_fast = compute_bootstrap_metric_replicates(y_true, y_prob, w1)
    # Independently recompute with sklearn sample_weight
    for b in range(25):
        pr_sk = average_precision_score(y_true, y_prob, sample_weight=w1[b])
        roc_sk = roc_auc_score(y_true, y_prob, sample_weight=w1[b])
        assert pr_fast[b] == pytest.approx(pr_sk, abs=1e-13)
        assert roc_fast[b] == pytest.approx(roc_sk, abs=1e-13)


def test_paired_bootstrap_delta_direction_ci_and_floor() -> None:
    reps_a = np.array([0.45, 0.46, 0.47, 0.48, 0.49])
    reps_b = np.array([0.40, 0.41, 0.42, 0.43, 0.44])
    res_pos = evaluate_paired_bootstrap_delta(0.47, 0.42, reps_a, reps_b)
    assert res_pos["point_diff"] == pytest.approx(0.05)
    assert res_pos["direction"] == "A > B"
    assert res_pos["ci_lower"] == pytest.approx(0.05)
    assert res_pos["ci_upper"] == pytest.approx(0.05)
    assert res_pos["p_raw"] == pytest.approx(1.0 / (5 + 1))

    res_neg = evaluate_paired_bootstrap_delta(0.42, 0.47, reps_b, reps_a)
    assert res_neg["direction"] == "A < B"
    assert res_neg["p_raw"] == pytest.approx(1.0 / 6.0)

    reps_mix_a = np.array([0.50, 0.40, 0.52, 0.38])
    reps_mix_b = np.array([0.45, 0.45, 0.47, 0.43])
    res_eq = evaluate_paired_bootstrap_delta(0.45, 0.45, reps_mix_a, reps_mix_b)
    assert res_eq["direction"] == "Equal"
    assert res_eq["p_raw"] == pytest.approx(1.0)


def test_holm_bonferroni_exact_hand_calculation() -> None:
    raw = np.array([0.04, 0.01, 0.02, 0.30])
    # Sorted: [0.01 (x4=0.04), 0.02 (x3=0.06), 0.04 (x2=0.08), 0.30 (x1=0.30)]
    expected = np.array([0.08, 0.04, 0.06, 0.30])
    adj = apply_holm_bonferroni(raw)
    assert np.allclose(adj, expected, atol=1e-12)

    # Monotonicity clamp case
    raw2 = np.array([0.012, 0.010, 0.050])
    # Sorted: [0.010*3=0.030, 0.012*2=0.024 -> clamped to 0.030, 0.050*1=0.050]
    assert np.allclose(apply_holm_bonferroni(raw2), np.array([0.030, 0.030, 0.050]), atol=1e-12)


def test_mcnemar_exact_binomial_and_chi2_boundaries() -> None:
    # Exact binomial boundary: total discordant = 10 (< 25): n10=8, n01=2
    yt_small = np.array([1] * 20, dtype=np.int64)
    pa_small = np.array([1] * 18 + [0] * 2, dtype=np.int64)  # wrong on 18, 19
    pb_small = np.array([1] * 10 + [0] * 8 + [1] * 2, dtype=np.int64)  # wrong on 10..17
    mc_exact = compute_mcnemar_test(yt_small, pa_small, pb_small)
    assert mc_exact["method"] == "exact_binomial"
    assert mc_exact["n10_a_correct_b_wrong"] == 8
    assert mc_exact["n01_a_wrong_b_correct"] == 2
    assert mc_exact["total_discordant"] == 10
    expected_p = binomtest(2, n=10, p=0.5, alternative="two-sided").pvalue
    assert mc_exact["p_raw"] == pytest.approx(expected_p, abs=1e-12)

    # Continuity-corrected chi2 boundary: total discordant = 30 (>= 25): n10=22, n01=8
    yt_big = np.array([1] * 50, dtype=np.int64)
    pa_big = np.array([1] * 42 + [0] * 8, dtype=np.int64)
    pb_big = np.array([1] * 20 + [0] * 22 + [1] * 8, dtype=np.int64)
    mc_chi2 = compute_mcnemar_test(yt_big, pa_big, pb_big)
    assert mc_chi2["method"] == "chi2_continuity_corrected"
    assert mc_chi2["n10_a_correct_b_wrong"] == 22
    assert mc_chi2["n01_a_wrong_b_correct"] == 8
    assert mc_chi2["total_discordant"] == 30
    expected_stat = ((abs(22 - 8) - 1.0) ** 2) / 30.0
    assert mc_chi2["statistic"] == pytest.approx(expected_stat, abs=1e-12)
    assert mc_chi2["p_raw"] == pytest.approx(chi2.sf(expected_stat, df=1), abs=1e-12)


def _write_synthetic_artifacts_tree(
    tmp_path: Path,
    prim_rows: int = 37_867,
    prim_neg: int = 32_576,
    prim_pos: int = 5_291,
    dedup_rows: int = 34_416,
    dedup_neg: int = 29_154,
    dedup_pos: int = 5_262,
) -> tuple[Path, Path]:
    """Create a complete synthetic 3-model Phase 3 artifact tree matching exact counts/IDs."""
    # Note: we allow fast tiny synthetic test sizes by monkeypatching expected counts in the test,
    # OR keep exact expected constants when testing real-sized alignment. Here use small N and patch.
    art_dir = tmp_path / "artifacts_phase3"
    proc_dir = tmp_path / "processed"
    (proc_dir / "manifests").mkdir(parents=True)

    rng = np.random.default_rng(RANDOM_SEED)
    y_prim = np.array([0] * prim_neg + [1] * prim_pos, dtype=np.int64)
    prim_ids = np.arange(prim_rows, dtype=np.int64)
    y_dedup = np.array([0] * dedup_neg + [1] * dedup_pos, dtype=np.int64)
    dedup_ids = np.arange(dedup_rows, dtype=np.int64)

    sens_df_dict: dict[str, object] = {ROW_ID_COL: np.arange(prim_rows + 10, dtype=np.int64)}
    for exp_id in SENSITIVITY_EXPERIMENTS:
        col = EXPERIMENTS[exp_id].manifest_column
        assert col is not None
        vals = np.array(["train"] * (prim_rows + 10), dtype=object)
        vals[:prim_rows] = "test"
        sens_df_dict[col] = vals
    pd.DataFrame(sens_df_dict).to_csv(proc_dir / "manifests" / "sensitivity_splits.csv", index=False)

    plan = [
        *[("primary", e, y_prim, prim_ids) for e in PRIMARY_EXPERIMENTS],
        *[("sensitivity", e, y_prim, prim_ids) for e in SENSITIVITY_EXPERIMENTS],
        *[("dedup", e, y_dedup, dedup_ids) for e in DEDUP_EXPERIMENTS],
    ]
    for fam_idx, fam in enumerate(MODEL_FAMILIES):
        (art_dir / fam / "summary").mkdir(parents=True)
        (art_dir / fam / "summary" / "run_manifest.json").write_text(
            json.dumps({"model_family": fam, "total_experiments": 19}), encoding="utf-8"
        )
        for mode, exp_id, yt, ids in plan:
            d = art_dir / fam / mode / exp_id
            d.mkdir(parents=True)
            base_sig = 0.25 if exp_id in ("C", "B", "C-S1", "B-S1") else 0.12
            yp = np.clip(0.15 + yt * (base_sig + 0.03 * fam_idx) + rng.normal(0, 0.08, size=len(yt)), 0.01, 0.99)
            tau_f1, tau_scr = 0.25, 0.15
            metrics_bundle = evaluate_all_metrics(yt, yp, {"tau_f1": tau_f1, "tau_screen": tau_scr, "ref_0.50": 0.50})
            summary = {
                "experiment_id": exp_id,
                "model_family": fam,
                "split_mode": mode,
                "num_features": 10,
                "partitions": {
                    "train": {"rows": len(yt), "class_0": int((yt == 0).sum()), "class_1": int((yt == 1).sum())},
                    "val": {"rows": len(yt), "class_0": int((yt == 0).sum()), "class_1": int((yt == 1).sum())},
                    "test": {"rows": len(yt), "class_0": int((yt == 0).sum()), "class_1": int((yt == 1).sum()), "positive_pct": 14.0},
                },
                "selected_configuration": {"config_id": f"{fam}_cfg"},
                "threshold_selection": {
                    "tau_f1": {"threshold": tau_f1, "val_f1": 0.45},
                    "tau_screen": {"threshold": tau_scr, "feasible_recall_target": True, "val_recall": 0.76, "val_specificity": 0.72},
                },
                "val_metrics": metrics_bundle,
                "test_metrics": metrics_bundle,
            }
            (d / "run_summary.json").write_text(json.dumps(summary), encoding="utf-8")
            pred_df = pd.DataFrame()
            if mode == "dedup":
                pred_df[DEDUP_ROW_ID_COL] = ids
                pred_df[SOURCE_ROW_ID_COL] = ids
            else:
                pred_df[ROW_ID_COL] = ids
            pred_df["y_true"] = yt
            pred_df["y_prob"] = yp
            pred_df["y_pred_tau_f1"] = (yp >= tau_f1).astype(np.int64)
            pred_df["y_pred_tau_screen"] = (yp >= tau_scr).astype(np.int64)
            pred_df["y_pred_ref_050"] = (yp >= 0.50).astype(np.int64)
            pred_df.to_csv(d / "test_predictions.csv", index=False)

    return art_dir, proc_dir


def test_end_to_end_synthetic_alignment_determinism_and_mismatch_rejection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.evaluation.model_comparison as mc_mod

    monkeypatch.setattr(mc_mod, "EXPECTED_PRIMARY_TEST_ROWS", 120)
    monkeypatch.setattr(mc_mod, "EXPECTED_PRIMARY_NEG", 95)
    monkeypatch.setattr(mc_mod, "EXPECTED_PRIMARY_POS", 25)
    monkeypatch.setattr(mc_mod, "EXPECTED_DEDUP_TEST_ROWS", 100)
    monkeypatch.setattr(mc_mod, "EXPECTED_DEDUP_NEG", 80)
    monkeypatch.setattr(mc_mod, "EXPECTED_DEDUP_POS", 20)

    art_dir, proc_dir = _write_synthetic_artifacts_tree(
        tmp_path, prim_rows=120, prim_neg=95, prim_pos=25, dedup_rows=100, dedup_neg=80, dedup_pos=20
    )

    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    m1 = run_model_comparison(art_dir, proc_dir, out1, n_bootstrap=40, seed=RANDOM_SEED, generate_plots=False)
    m2 = run_model_comparison(art_dir, proc_dir, out2, n_bootstrap=40, seed=RANDOM_SEED, generate_plots=False)

    assert m1["bootstrap_replicate_digests"] == m2["bootstrap_replicate_digests"]
    assert m1["multiplicity_families"]["primary_confirmatory_pr_auc_m"] == 24
    assert m1["multiplicity_families"]["primary_mcnemar_combined_m"] == 48
    assert m1["multiplicity_families"]["secondary_sensitivity_m"] == 18
    assert m1["multiplicity_families"]["dedup_exploratory_m"] == 9

    pd.testing.assert_frame_equal(
        pd.read_csv(out1 / "primary_confirmatory_bootstrap_m24.csv"),
        pd.read_csv(out2 / "primary_confirmatory_bootstrap_m24.csv"),
    )
    pd.testing.assert_frame_equal(
        pd.read_csv(out1 / "primary_mcnemar_m24_m48.csv"),
        pd.read_csv(out2 / "primary_mcnemar_m24_m48.csv"),
    )

    # Confirm no sensitivity rows exist in paired bootstrap files
    sens_table = pd.read_csv(out1 / "own_signature_sensitivity_ci.csv")
    assert len(sens_table) == 18

    # Perturbing row_id order in one model must fail alignment verification immediately
    bad_pred_path = art_dir / "xgboost" / "primary" / "C" / "test_predictions.csv"
    bad_df = pd.read_csv(bad_pred_path)
    bad_df[ROW_ID_COL] = bad_df[ROW_ID_COL].to_numpy()[::-1]
    bad_df.to_csv(bad_pred_path, index=False)
    with pytest.raises(AssertionError, match="Primary row_id order mismatch"):
        load_and_verify_saved_runs(artifacts_dir=art_dir, processed_dir=proc_dir)


def test_real_model_comparison_artifacts_if_generated() -> None:
    manifest_path = DEFAULT_OUTPUT_DIR / "comparison_manifest.json"
    if not manifest_path.exists():
        pytest.skip("Full Phase 3 Step 5 comparison artifacts not generated yet.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["n_bootstrap"] == 1000
    assert manifest["random_seed"] == RANDOM_SEED
    assert manifest["multiplicity_families"] == {
        "primary_confirmatory_pr_auc_m": 24,
        "primary_confirmatory_roc_auc_m": 24,
        "primary_mcnemar_per_threshold_m": 24,
        "primary_mcnemar_combined_m": 48,
        "secondary_sensitivity_m": 18,
        "dedup_exploratory_m": 9,
    }
    assert len(manifest["generated_figures"]) == 6
    for p_str in manifest["generated_figures"].values():
        assert Path(p_str).exists()

    assert len(pd.read_csv(DEFAULT_OUTPUT_DIR / "primary_confirmatory_bootstrap_m24.csv")) == 24
    assert len(pd.read_csv(DEFAULT_OUTPUT_DIR / "primary_mcnemar_m24_m48.csv")) == 48
    assert len(pd.read_csv(DEFAULT_OUTPUT_DIR / "secondary_sensitivity_bootstrap_m18.csv")) == 18
    assert len(pd.read_csv(DEFAULT_OUTPUT_DIR / "secondary_sensitivity_mcnemar_m18.csv")) == 36
    assert len(pd.read_csv(DEFAULT_OUTPUT_DIR / "dedup_exploratory_bootstrap_m9.csv")) == 9
    assert len(pd.read_csv(DEFAULT_OUTPUT_DIR / "dedup_exploratory_mcnemar_m9.csv")) == 18
    assert len(pd.read_csv(DEFAULT_OUTPUT_DIR / "own_signature_sensitivity_ci.csv")) == 18
    assert len(pd.read_csv(DEFAULT_OUTPUT_DIR / "dedup_descriptive_ci.csv")) == 9
