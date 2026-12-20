# DiaPrevent — Phase 5.12 Publication Figure & Table Inventory

**Document:** `reports/phase5_12_figure_table_inventory.md`  
**Phase:** Phase 5.12 — Research Paper & Academic Documentation (`Stage 5.12.4`)  
**Tracked Figure Directory:** `docs/research/figures/`  
**Purpose:** Catalogs every figure and table included in `docs/research/diaprevent_research_paper.md`, verifying readable visual inspection, exact source origin, and SHA-256 reproducibility.

---

## 1. Publication Figures Inventory (`12` Figures in `docs/research/figures/`)

| Fig # | Filename (`docs/research/figures/`) | SHA-256 Prefix (Verified) | Upstream Origin / Generation Basis | Caption Focus & Verification |
|---:|---|---|---|---|
| **Figure 1** | `fig1_dual_control_workflow.png` | `17d14c70867079c8` | Generated cleanly from locked Phase 1–4 parameters (`matplotlib`) | End-to-end DiaPrevent methodology and Dual-Control splitting pipeline (`253,680` UCI rows -> domain blocks -> 3 split tracks -> validation PR-AUC selection -> Holm–Bonferroni inference, calibration, SHAP -> gated application boundary). Visually verified. |
| **Figure 2** | `fig2_dataset_prevalence_overview.png` | `58d49e8fe4c035ba` | Computed directly from `data/raw/diabetes_health_indicators.csv` (`matplotlib`) | Three-panel exploratory target prevalence overview across `GenHlth` (`2.5%` to `37.9%`), adult `Age` brackets (`1.4%` to `21.9%`), and binary indicators (`CHD/MI 33.0%` down to `HvyAlcohol 5.8%`). Visually verified. |
| **Figure 3** | `fig3_primary_pr_auc_comparison.png` | `b1f87b28526e8d88` | Copied identically from `artifacts/phase3/model_comparison/figures/fig1_primary_pr_auc_comparison.png` | Primary benchmark (`n_test = 37,867`) PR-AUC across all 10 tracks and 3 model families with 95% stratified bootstrap CIs and `0.1397` chance baseline. Visually verified. |
| **Figure 4** | `fig4_paired_bootstrap_differences.png` | `fa9b90f5c6c4caec` | Copied identically from `artifacts/phase3/model_comparison/figures/fig3_paired_bootstrap_differences.png` | Confirmatory paired bootstrap differences (`B = 1,000`, `seed = 42`, `m = 24` Holm–Bonferroni) for $\Delta$PR-AUC and $\Delta$ROC-AUC across feature-group and model-family hypotheses. Visually verified. |
| **Figure 5** | `fig5_ablation_and_sensitivity.png` | `46058a383e25e746` | Copied identically from `artifacts/phase3/model_comparison/figures/fig4_feature_group_ablation_and_sensitivity.png` | Side-by-side comparison of primary feature-group progression (`D0 -> C` with `S1`/`S2` exclusions) and descriptive own-signature sensitivity tracks (`mode="sensitivity"`). Visually verified. |
| **Figure 6** | `fig6_screening_recall_specificity.png` | `34f7b2295cf9347e` | Copied identically from `artifacts/phase3/model_comparison/figures/fig5_screening_recall_specificity.png` | Test sensitivity (recall) vs. specificity under validation-frozen $\tau^*_{\text{screen}}$ cutoffs relative to the `0.75` validation recall target. Visually verified. |
| **Figure 7** | `fig7_primary_c_reliability.png` | `357f5223e5e5b881` | Copied identically from `artifacts/phase3/calibration/figures/cal_fig1_primary_c_reliability.png` | Quantile reliability, uniform reliability, and predicted probability density on `Primary C` (`LR`, `RF`, `XGB`), demonstrating strong native calibration of unweighted `XGBoost C` (`ECE_q = 0.0041`). Visually verified. |
| **Figure 8** | `fig8_cs2_calibration_anomaly.png` | `dc3d3b40579a9f5e` | Copied identically from `artifacts/phase3/calibration/figures/cal_fig3_cs2_anomaly_diagnostic.png` | Root-cause diagnostic of `Primary C-S2 XGBoost` (`Brier = 0.1827`), isolating prior-odds shift from `scale_pos_weight = 6.1845` selected by a `+0.00046` validation PR-AUC margin. Visually verified. |
| **Figure 9** | `fig9_xgb_c_shap_beeswarm.png` | `b4d7273936b3223b` | Copied identically from `artifacts/phase3/explainability/figures/exp_fig1_xgb_c_beeswarm.png` | Global log-odds SHAP beeswarm across all 21 predictors on `XGBoost Primary C` (`n = 1,000` stratified test rows). Visually verified. |
| **Figure 10** | `fig10_feature_group_shap_shares.png` | `b323dd5cdba7f4c8` | Copied identically from `artifacts/phase3/explainability/figures/exp_fig3_feature_group_shares.png` | Domain-block (`L`, `H`, `D`) normalized attribution shares across `A`, `B`, `C` and `S1`/`S2` exclusions, showing lifestyle contraction (`26.55% -> 5.04%`) and `S2` rebound (`9.78%`). Visually verified. |
| **Figure 11** | `fig11_xgb_c_shap_dependence.png` | `6cdf4770df24d0b5` | Copied identically from `artifacts/phase3/explainability/figures/exp_fig4_xgb_c_dependence.png` | Non-linear SHAP log-odds dependence across `GenHlth`, `BMI`, `Age`, and `HighBP` (`XGBoost Primary C`). Visually verified. |
| **Figure 12** | `fig12_local_shap_composite.png` | `2ed0845c06d77dd4` | 2×2 lossless composite of `local_fig1_tp.png`, `local_fig2_tn.png`, `local_fig3_fp.png`, `local_fig4_fn.png` (`PIL`) | Local SHAP waterfall explanations for four representative anonymous primary test observations (`158678` TP, `30895` TN, `34325` FP, `80687` FN). Visually verified. |

---

## 2. Publication Tables Inventory (`11` Tables in Manuscript)

| Table # | Section | Content Summary | Authoritative Data Source |
|---:|---|---|---|
| **Table 1** | 3. Dataset Description | Complete 21-predictor schema (`L`, `H`, `D`), measurement scales, domain bounds, prevalence contrasts, and measurement limitations | `reports/dataset_profile.md`, `reports/phase3_final_experimental_report.md` |
| **Table 2** | 4. Methodology | Ten experimental tracks (`D0`–`C-S2`), exact feature counts, Dual-Control split sizes, positive rates, and cross-split signature overlap | `reports/phase3_modeling_protocol.md`, `reports/phase3_final_experimental_report.md` |
| **Table 3** | 5. Experimental Setup | Pre-specified hyperparameter search grids (`8` configs × `3` model families) and frozen runtime versions (`seed = 42`) | `artifacts/phase3/*/summary/run_manifest.json` |
| **Table 4** | 6.1 Validation Selection | Strict pre-test `val PR-AUC`, `ROC-AUC`, `Brier`, and selected configuration IDs across all `10` primary experiments | `artifacts/phase3/model_comparison/validation_selection_summary.csv` |
| **Table 5** | 6.2 Primary Test Metrics | Full `30`-row primary test evaluation (`n = 37,867`): PR-AUC [95% CI], ROC-AUC [95% CI], Brier, $\tau^*_{\text{F1}}$, F1, $\tau^*_{\text{screen}}$, Prec/Rec/Spec/BalAcc | `artifacts/phase3/model_comparison/primary_metrics_with_ci.csv` |
| **Table 6** | 6.3 Paired Bootstrap Inference | All `24` confirmatory paired bootstrap contrasts ($\Delta$PR-AUC & $\Delta$ROC-AUC, 95% CIs, $p_{\text{raw}}$, $p_{\text{Holm}}$ for $m=24$) | `artifacts/phase3/model_comparison/primary_confirmatory_bootstrap_m24.csv` |
| **Table 7** | 6.3 McNemar Cutoff Contrasts | Representative paired McNemar tests (`C vs B`, `C vs A`, `B vs A`, `B vs D0`, `RF/XGB/LR`) at $\tau^*_{\text{F1}}$ and $\tau^*_{\text{screen}}$ with exact log-space Holm $p$-values | `reports/phase3_final_experimental_report.md`, `primary_mcnemar_m24_m48.csv` |
| **Table 8** | 6.4 Sensitivity & Dedup | `S1`/`S2` paired sensitivity (`m_3 = 18`), descriptive own-signature sensitivity (`mode="sensitivity"`), and exact `(X, y)` deduplication (`mode="dedup"`, `n_test = 34,416`) | `secondary_sensitivity_bootstrap_m18.csv`, `own_signature_sensitivity_ci.csv`, `dedup_descriptive_ci.csv` |
| **Table 9** | 6.5 Calibration Audit | Native probability calibration on `Primary C` and `Primary C-S2` prior-odds comparison (`Brier`, `BSS`, `LogLoss`, `Slope`, `Intercept@1`, `ECE_u`, `ECE_q`) | `artifacts/phase3/calibration/calibration_summary.csv` |
| **Table 10** | 7. Explainability Analysis | Global SHAP top-feature consensus and domain-block (`L`/`H`/`D`) attribution shifts across `A`, `B`, `C`, `C-S1`, and `C-S2` | `reports/phase3_explainability_report.md` |
| **Table 11** | 7.2 Local Case Studies | Local SHAP summary across four anonymous `Primary C` test records (`158678` TP, `30895` TN, `34325` FP, `80687` FN) | `reports/phase3_explainability_report.md` |
