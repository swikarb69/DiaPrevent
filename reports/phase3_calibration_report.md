# DiaPrevent — Phase 3 Step 6: Probability Calibration Report

**Experiment Phase:** Phase 3, Step 6 — Calibration Audit  
**Protocol Authority:** `reports/phase3_modeling_protocol.md`  
**Generated Artifacts:** `artifacts/phase3/calibration/`  
**Evaluation Basis:** Existing locked Phase 3 test predictions across all **39** runs (`10` primary + `3` dedup × `3` model families) with **no model retraining** and **no unapproved post-hoc recalibration**.

---

## 1. Scope & Protocol Compliance

1. **Pre-registered Metrics Only:** Evaluates full-precision saved test probabilities (`y_prob` in `test_predictions.csv`) against `Diabetes_binary = 1` using:
   - **Brier Score** (`brier_score_loss`), **Brier Skill Score** (`1 - Brier / Brier_climatology`, where `Brier_climatology = p*(1-p)` is `0.120203` on the primary test set of `37,867` rows and `0.129517` on the dedup test set of `34,416` rows),
   - **Log Loss** (`log_loss`, clipping probabilities at `1e-12`),
   - **Calibration-in-the-Large** (`mean(y_prob) - mean(y_true)`),
   - **Logistic Recalibration Fit** (`logit(y_true) ~ alpha + beta * logit(y_prob)`): joint intercept `alpha`, **calibration slope** `beta` (`beta = 1.0` ideal), and **intercept-at-slope-1** (`alpha | beta=1`),
   - **10-bin Expected Calibration Error (ECE)** and **Maximum Calibration Error (MCE)** under both **uniform width** (`[0.0, 0.1), ..., [0.9, 1.0]`) and **equal-frequency quantile** binning strategies.
2. **No Unapproved Post-hoc Recalibration:** `reports/phase3_modeling_protocol.md` does not authorize fitting Platt scaling or Isotonic regression on validation data. Consistent with protocol fidelity (`calibration_manifest.json`: `"post_hoc_calibration_applied": false`), all calibration diagnostics and deficiencies are reported transparently on the models' native predicted probabilities.
3. **Traceability:** Input artifact SHA-256 hashes, run manifests, library versions (`Python 3.11.15`, `scikit-learn 1.9.1`, `numpy 2.4.6`, `pandas 3.1.2`, `scipy 1.17.1`, `matplotlib 3.11.2`), and per-bin calibration data (`calibration_bins.csv`, 780 rows) are stored under `artifacts/phase3/calibration/`.

---

## 2. Primary Test Set Calibration Summary

Observed primary test prevalence across all `n = 37,867` rows is **`0.139726`** (`5,291` positives, `32,576` negatives; climatology Brier reference = `0.120203`).

### 2.1 Experiment `C` (Full L+H+D Feature Set)

| Model Family | Selected Config | Weighting Policy | Mean `y_prob` | CITL Diff | Brier Score | BSS vs Clim | Log Loss | Calib Slope | Uniform ECE (10) | Quantile ECE (10) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **XGBoost** | `xgb_d5_lr0.05_unweighted` | `unit` (`1.0`) | `0.139141` | `-0.000585` | **`0.096558`** | **`+0.1967`** | **`0.311383`** | **`0.9973`** | **`0.005237`** | **`0.004121`** |
| **Random Forest** | `rf_d16_leaf20_unweighted` | `None` | `0.139199` | `-0.000527` | `0.097017` | `+0.1929` | `0.313372` | `1.1297` | `0.009303` | `0.010362` |
| **Logistic Regression** | `lr_c0.1_unweighted` | `None` | `0.139148` | `-0.000578` | `0.098257` | `+0.1826` | `0.317151` | `1.0114` | `0.007308` | `0.009533` |

**Interpretation for Primary `C`:**
- All three unweighted full-feature models exhibit **strong probability calibration** without post-hoc adjustment.
- **XGBoost (`Primary C`)** achieves the best calibration across every proper scoring and binning metric (`Brier = 0.096558`, `LogLoss = 0.311383`, slope `0.9973`, quantile ECE `0.004121`).
- **Random Forest (`Primary C`)** shows a slightly steeper logistic calibration slope (`1.1297`), indicating mild probability compression away from `0` and `1` (underconfidence at extreme predicted probabilities) typical of regularized bagged trees (`min_samples_leaf=20`), yielding slightly higher quantile ECE (`0.010362`) than XGBoost (`0.004121`).
- **Logistic Regression (`Primary C`)** achieves near-unit slope (`1.0114`) and low uniform ECE (`0.007308`), though higher Brier/log-loss due to its linear functional form.

### 2.2 Complete Calibration Table Across All 39 Runs

| Mode | Exp | Family | Config | Weighting | Mean `p` | Obs Prev | Brier | BSS | LogLoss | Slope | Interc @ Slope=1 | Unif ECE | Quant ECE |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| primary | D0 | LR | `lr_c0.01_unweighted` | `None` | 0.1393 | 0.1397 | 0.1132 | +0.0582 | 0.3732 | 1.0431 | +0.0041 | 0.0076 | 0.0096 |
| primary | A0 | LR | `lr_c0.01_unweighted` | `None` | 0.1394 | 0.1397 | 0.1177 | +0.0205 | 0.3941 | 1.0262 | +0.0024 | 0.0021 | 0.0104 |
| primary | B0 | LR | `lr_c1.0_unweighted` | `None` | 0.1389 | 0.1397 | 0.0997 | +0.1703 | 0.3240 | 1.0256 | +0.0083 | 0.0080 | 0.0085 |
| primary | A | LR | `lr_c1.0_unweighted` | `None` | 0.1395 | 0.1397 | 0.1122 | +0.0666 | 0.3688 | 0.9569 | +0.0016 | 0.0067 | 0.0082 |
| primary | B | LR | `lr_c10.0_unweighted` | `None` | 0.1390 | 0.1397 | 0.0985 | +0.1804 | 0.3180 | 1.0066 | +0.0073 | 0.0074 | 0.0088 |
| primary | C | LR | `lr_c0.1_unweighted` | `None` | 0.1391 | 0.1397 | 0.0983 | +0.1826 | 0.3172 | 1.0114 | +0.0059 | 0.0073 | 0.0095 |
| primary | B-S1 | LR | `lr_c0.1_unweighted` | `None` | 0.1391 | 0.1397 | 0.0987 | +0.1788 | 0.3191 | 1.0119 | +0.0061 | 0.0077 | 0.0095 |
| primary | C-S1 | LR | `lr_c0.1_unweighted` | `None` | 0.1393 | 0.1397 | 0.0985 | +0.1809 | 0.3182 | 1.0103 | +0.0044 | 0.0073 | 0.0096 |
| primary | B-S2 | LR | `lr_c10.0_unweighted` | `None` | 0.1389 | 0.1397 | 0.1016 | +0.1545 | 0.3310 | 1.0116 | +0.0077 | 0.0084 | 0.0068 |
| primary | C-S2 | LR | `lr_c10.0_unweighted` | `None` | 0.1391 | 0.1397 | 0.1012 | +0.1577 | 0.3295 | 1.0104 | +0.0067 | 0.0083 | 0.0076 |
| primary | D0 | RF | `rf_d10_leaf20_balanced_sub` | `balanced_subsample` | 0.4440 | 0.1397 | **0.2202** | **-0.8323** | 0.6199 | 0.9137 | **-1.8043** | 0.3043 | 0.3043 |
| primary | A0 | RF | `rf_d10_leaf20_balanced_sub` | `balanced_subsample` | 0.4844 | 0.1397 | **0.2397** | **-0.9945** | 0.6717 | 0.9817 | **-1.8215** | 0.3447 | 0.3447 |
| primary | B0 | RF | `rf_d10_leaf5_unweighted` | `None` | 0.1390 | 0.1397 | 0.0985 | +0.1807 | 0.3199 | 1.1257 | +0.0072 | 0.0084 | 0.0083 |
| primary | A | RF | `rf_d10_leaf5_unweighted` | `None` | 0.1396 | 0.1397 | 0.1117 | +0.0705 | 0.3673 | 1.0077 | +0.0011 | 0.0019 | 0.0025 |
| primary | B | RF | `rf_d16_leaf20_unweighted` | `None` | 0.1392 | 0.1397 | 0.0972 | +0.1917 | 0.3138 | 1.0714 | +0.0058 | 0.0065 | 0.0067 |
| primary | C | RF | `rf_d16_leaf20_unweighted` | `None` | 0.1392 | 0.1397 | 0.0970 | +0.1929 | 0.3134 | 1.1297 | +0.0053 | 0.0093 | 0.0104 |
| primary | B-S1 | RF | `rf_d16_leaf20_unweighted` | `None` | 0.1391 | 0.1397 | 0.0973 | +0.1902 | 0.3146 | 1.0719 | +0.0065 | 0.0069 | 0.0069 |
| primary | C-S1 | RF | `rf_d16_leaf20_unweighted` | `None` | 0.1392 | 0.1397 | 0.0971 | +0.1923 | 0.3138 | 1.0921 | +0.0057 | 0.0072 | 0.0082 |
| primary | B-S2 | RF | `rf_d10_leaf20_unweighted` | `None` | 0.1389 | 0.1397 | 0.1003 | +0.1654 | 0.3265 | 1.0929 | +0.0080 | 0.0071 | 0.0078 |
| primary | C-S2 | RF | `rf_d16_leaf20_unweighted` | `None` | 0.1391 | 0.1397 | 0.1001 | +0.1677 | 0.3256 | 1.0933 | +0.0064 | 0.0072 | 0.0085 |
| primary | D0 | XGB | `xgb_d3_lr0.05_balanced` | `train_ratio` | 0.4481 | 0.1397 | **0.2219** | **-0.8456** | 0.6239 | 0.9516 | **-1.8176** | 0.3084 | 0.3084 |
| primary | A0 | XGB | `xgb_d5_lr0.1_balanced` | `train_ratio` | 0.4845 | 0.1397 | **0.2398** | **-0.9951** | 0.6719 | 0.9811 | **-1.8221** | 0.3448 | 0.3448 |
| primary | B0 | XGB | `xgb_d3_lr0.1_unweighted` | `unit` | 0.1388 | 0.1397 | 0.0983 | +0.1823 | 0.3188 | 1.0188 | +0.0095 | 0.0043 | 0.0032 |
| primary | A | XGB | `xgb_d3_lr0.1_balanced` | `train_ratio` | 0.4420 | 0.1397 | **0.2177** | **-0.8114** | 0.6150 | 0.9487 | **-1.8196** | 0.3022 | 0.3022 |
| primary | B | XGB | `xgb_d3_lr0.1_unweighted` | `unit` | 0.1390 | 0.1397 | 0.0969 | +0.1942 | 0.3124 | 1.0033 | +0.0071 | 0.0025 | 0.0041 |
| primary | C | XGB | `xgb_d5_lr0.05_unweighted` | `unit` | 0.1391 | 0.1397 | 0.0966 | +0.1967 | 0.3114 | 0.9973 | +0.0061 | 0.0052 | 0.0041 |
| primary | B-S1 | XGB | `xgb_d3_lr0.1_unweighted` | `unit` | 0.1390 | 0.1397 | 0.0971 | +0.1925 | 0.3136 | 1.0019 | +0.0076 | 0.0041 | 0.0044 |
| primary | C-S1 | XGB | `xgb_d3_lr0.1_unweighted` | `unit` | 0.1391 | 0.1397 | 0.0968 | +0.1943 | 0.3127 | 1.0018 | +0.0062 | 0.0049 | 0.0055 |
| primary | B-S2 | XGB | `xgb_d3_lr0.05_unweighted` | `unit` | 0.1389 | 0.1397 | 0.1001 | +0.1672 | 0.3258 | 1.0036 | +0.0079 | 0.0032 | 0.0035 |
| primary | C-S2 | XGB | `xgb_d3_lr0.1_balanced` | `train_ratio` | 0.3921 | 0.1397 | **0.1827** | **-0.5197** | 0.5334 | 0.9926 | **-1.8108** | 0.2524 | 0.2524 |
| dedup | A | LR | `lr_c0.1_unweighted` | `None` | 0.1528 | 0.1529 | 0.1208 | +0.0674 | 0.3914 | 1.0318 | +0.0004 | 0.0064 | 0.0054 |
| dedup | B | LR | `lr_c0.1_unweighted` | `None` | 0.1536 | 0.1529 | 0.1072 | +0.1724 | 0.3433 | 1.0109 | -0.0069 | 0.0070 | 0.0071 |
| dedup | C | LR | `lr_c0.1_unweighted` | `None` | 0.1536 | 0.1529 | 0.1068 | +0.1758 | 0.3420 | 1.0129 | -0.0070 | 0.0059 | 0.0071 |
| dedup | A | RF | `rf_d10_leaf5_balanced_sub` | `balanced_subsample` | 0.4456 | 0.1529 | **0.2171** | **-0.6761** | 0.6133 | 1.0449 | **-1.6732** | 0.2927 | 0.2927 |
| dedup | B | RF | `rf_d10_leaf20_unweighted` | `None` | 0.1533 | 0.1529 | 0.1062 | +0.1801 | 0.3407 | 1.1464 | -0.0040 | 0.0117 | 0.0118 |
| dedup | C | RF | `rf_d16_leaf20_unweighted` | `None` | 0.1533 | 0.1529 | 0.1057 | +0.1842 | 0.3385 | 1.1310 | -0.0041 | 0.0102 | 0.0101 |
| dedup | A | XGB | `xgb_d3_lr0.1_unweighted` | `unit` | 0.1528 | 0.1529 | 0.1202 | +0.0721 | 0.3892 | 1.0209 | +0.0010 | 0.0018 | 0.0049 |
| dedup | B | XGB | `xgb_d3_lr0.1_unweighted` | `unit` | 0.1532 | 0.1529 | 0.1055 | +0.1851 | 0.3378 | 0.9997 | -0.0035 | 0.0036 | 0.0037 |
| dedup | C | XGB | `xgb_d3_lr0.1_balanced` | `train_ratio` | 0.3921 | 0.1529 | **0.1809** | **-0.3964** | 0.5261 | 0.9972 | **-1.7098** | 0.2392 | 0.2392 |

Exact full-precision values are recorded in `artifacts/phase3/calibration/calibration_summary.csv`.

---

## 3. Root-Cause Investigation: The `C-S2` XGBoost Brier Score Anomaly (`0.1827`)

During Step 5 comparison, `Primary C-S2 XGBoost` exhibited an unusually high test Brier score (`0.182678`) compared with `Primary C-S2 Random Forest` (`0.100050`), `Primary C-S2 Logistic Regression` (`0.101246`), and `Primary B-S2 XGBoost` (`0.100103`), despite `C-S2` achieving higher PR-AUC (`0.4090` test PR-AUC vs `B-S2` `0.4034`).

Audit file `artifacts/phase3/calibration/cs2_anomaly_investigation.json` and `artifacts/phase3/xgboost/primary/C-S2/validation_configs.json` establish the exact cause:

1. **No Alignment, Data, or Metric Bug:** Test predictions align identically (`37,867` rows, observed prevalence `0.139726`), and independent `brier_score_loss` / `log_loss` recalculation reproduces saved metrics to `< 1e-12`.
2. **Validation PR-AUC Tie-Margin Selected a Weighted Configuration:** On validation data:
   - **`xgb_d3_lr0.1_balanced`** (`scale_pos_weight = 6.184476`): `val PR-AUC = 0.405036`, `val ROC-AUC = 0.812205`, **`val Brier = 0.183519`**.
   - **`xgb_d3_lr0.05_unweighted`** (`scale_pos_weight = 1.0`): `val PR-AUC = 0.404575`, `val ROC-AUC = 0.811626`, **`val Brier = 0.099702`**.
   - Strictly following the approved validation PR-AUC selection rule, `xgb_d3_lr0.1_balanced` won by `+0.000461` (`0.405036` vs `0.404575`), even though its validation Brier was `+0.0838` higher.
3. **Mathematical Prior-Odds Shift Confirmed:** Inverse class weighting (`w = n_neg_train / n_pos_train = 6.184476`) shifts the target log-odds by `+\ln(w) = +1.822042`:
   - On test data, logistic calibration slope for `Primary C-S2 XGBoost` is **`0.9926`** (rank ordering is well preserved on the logit scale).
   - Calibration intercept at slope 1 is **`-1.8108`**, closely matching the theoretical inverse shift `-ln(6.184476) = -1.8220`.
   - Mean predicted probability increases from `0.1397` to **`0.3921`** (`calibration-in-the-large = +0.2524`, `ECE = 0.2524`, `BSS = -0.5197`).
4. **Uniform Pattern Across All 8 Balanced Winners:** All 8 cost-weighted winning configurations across RF and XGB (`primary D0/A0/A/C-S2` and `dedup A/C`) exhibit the exact same theoretical log-odds intercept offset (`-1.8043` to `-1.8221` on primary where `w ≈ 6.1845`; `-1.6732` and `-1.7098` on dedup where `w ≈ 5.54`). Conversely, all 31 unweighted winning configurations exhibit near-zero intercept-at-slope-1 (`-0.0070` to `+0.0095`) and `BSS` from `+0.0205` to `+0.1967`.

---

## 4. Visual Diagnostics Generated

Four diagnostic figures were saved under `artifacts/phase3/calibration/figures/`:
1. `cal_fig1_primary_c_reliability.png` — Quantile reliability diagrams + predicted probability distributions for `Primary C` (`LR`, `RF`, `XGB`), confirming near-diagonal empirical alignment (`Brier <= 0.0983`).
2. `cal_fig2_brier_ece_summary.png` — Cross-experiment comparison of Brier score and Uniform ECE-10 across all `10` primary experiments (`unit` vs `balanced` winners highlighted clearly).
3. `cal_fig3_cs2_anomaly_diagnostic.png` — Validation PR-AUC vs Validation Brier across all `8` `Primary C-S2 XGBoost` candidates alongside `C-S2` reliability curves vs `LR` and `RF`.
4. `cal_fig4_calibration_slope_intercept.png` — Calibration Slope vs Calibration Intercept-at-Slope-1 across all `39` runs, demonstrating the bimodal cluster separating unweighted (`intercept ≈ 0`) from cost-weighted (`intercept ≈ -ln(w)`) models.

---

## 5. Practical & Research Implications

1. **Do Not Use Raw `y_prob` from Cost-Weighted Models as Prevalence Estimates:** Whenever validation PR-AUC selects a class-weighted (`scale_pos_weight = train_ratio` or `class_weight = balanced_subsample`) model (`D0`, `A0`, `XGB A`, `XGB C-S2`, `dedup RF A`, `dedup XGB C`), raw probabilities overestimate diabetes-status prevalence by `+24` to `+34` percentage points (`mean p ≈ 0.39–0.48` vs `0.14`).
2. **Thresholded Screening/F1 Decisions Remain Valid:** Because prior-odds weighting acts as a monotonic shift on log-odds (`calibration slope ≈ 0.95–1.04`) and both `tau_F1` and `tau_screen` were frozen on validation data on the same weighted probability scale, Step 5 precision/recall/F1/specificity evaluations are mathematically unaffected.
3. **Future Deployment Requirement (Beyond Phase 3 Scope):** Any future risk-scoring deployment must either select an unweighted configuration when raw probability estimates are required (`xgb_d5_lr0.05_unweighted` in `Primary C` achieves both top PR-AUC and `0.0041` quantile ECE natively) or apply validation-fitted post-hoc recalibration under an explicitly amended protocol.
