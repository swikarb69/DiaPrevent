# DiaPrevent — Phase 3, Step 4: XGBoost Experiments Report

**Project:** DiaPrevent — AI-Assisted Diabetes Risk Assessment and Preventive Health Platform
**Report File:** `reports/phase3_xgboost_report.md`
**Protocol Reference:** `reports/phase3_modeling_protocol.md`
**Model Family:** XGBoost (`xgboost.XGBClassifier`)
**Random Seed:** `42`
**Scope Notice:** This report covers the **XGBoost experiments only**. Formal multi-family comparisons (paired bootstrap and McNemar's tests across Logistic Regression, Random Forest, and XGBoost), SHAP explainability, calibration analysis, and final experimental conclusions belong to subsequent Phase 3 steps. No claim is made here that XGBoost is superior to any other model family.

---

## 1. Objective and Scope

This milestone implements and evaluates the gradient-boosted tree architecture (**XGBoost**) across all `19` approved Phase 3 experiments strictly under `reports/phase3_modeling_protocol.md`:

- Fit tree preprocessing (`build_tree_preprocessor`) and all `8` pre-specified XGBoost configurations exclusively on `train` (with training-only `scale_pos_weight` computation).
- Select the winning configuration per run solely using validation **PR-AUC** (with deterministic tie-breakers) and select operating thresholds ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$) exclusively on validation probabilities.
- Evaluate each selected pipeline **once** on the locked `test` split without post-test tuning or threshold adjustment.
- **No cross-family claims:** Comparative significance testing across LR, RF, and XGBoost is deferred to Phase 3 Step 5.

---

## 2. Dataset and Target Limitations

- **Source:** CDC Diabetes Health Indicators (UCI ID `891`; raw CSV SHA-256 `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`).
- **Target (`Diabetes_binary`):** `0` = no diabetes (`86.07%` primary); `1` = **prediabetes or diabetes** (`13.93%` primary; `15.29%` deduplicated).
- **Scientific Scope Boundaries:**
  - Cross-sectional self-reported U.S. adult (`18+`) BRFSS survey data—models classify current diabetes-related status rather than predicting future diabetes onset.
  - Outputs are research probability estimates, **not** clinical diagnoses and **not** applicable to pediatric populations.

---

## 3. Dependency & Runtime Environment

`xgboost` was absent from `.venv` prior to Step 4. Compatible dependency `xgboost>=2.1.0` was added to `requirements.txt` and installed cleanly without upgrading any unrelated packages or changing the Python interpreter (`pip check`: no broken requirements):

- **Python:** `3.11.15`
- **xgboost:** `3.2.0`
- **scikit-learn:** `1.9.1`
- **NumPy:** `2.4.6`
- **pandas:** `3.1.2`
- **joblib:** `1.6.0`

---

## 4. Exact Eight Approved Configurations

All `19` experiments evaluated the exact eight pre-specified XGBoost configurations from Section 8 of `reports/phase3_modeling_protocol.md` (`n_estimators=300`, `subsample=0.8`, `colsample_bytree=0.8`, `eval_metric="aucpr"`, `tree_method="hist"`, `random_state=42`, `n_jobs=-1`):

| Config ID | `n_estimators` | `max_depth` | `learning_rate` | `scale_pos_weight` Policy | `subsample` | `colsample_bytree` | `eval_metric` |
|---|---:|---:|---:|---|---:|---:|---|
| `xgb_d3_lr0.05_unweighted` | `300` | `3` | `0.05` | `1.0` (`unit`) | `0.8` | `0.8` | `"aucpr"` |
| `xgb_d3_lr0.05_balanced` | `300` | `3` | `0.05` | `n_neg_train / n_pos_train` (`train_ratio`) | `0.8` | `0.8` | `"aucpr"` |
| `xgb_d3_lr0.1_unweighted` | `300` | `3` | `0.1` | `1.0` (`unit`) | `0.8` | `0.8` | `"aucpr"` |
| `xgb_d3_lr0.1_balanced` | `300` | `3` | `0.1` | `n_neg_train / n_pos_train` (`train_ratio`) | `0.8` | `0.8` | `"aucpr"` |
| `xgb_d5_lr0.05_unweighted` | `300` | `5` | `0.05` | `1.0` (`unit`) | `0.8` | `0.8` | `"aucpr"` |
| `xgb_d5_lr0.05_balanced` | `300` | `5` | `0.05` | `n_neg_train / n_pos_train` (`train_ratio`) | `0.8` | `0.8` | `"aucpr"` |
| `xgb_d5_lr0.1_unweighted` | `300` | `5` | `0.1` | `1.0` (`unit`) | `0.8` | `0.8` | `"aucpr"` |
| `xgb_d5_lr0.1_balanced` | `300` | `5` | `0.1` | `n_neg_train / n_pos_train` (`train_ratio`) | `0.8` | `0.8` | `"aucpr"` |

*(Training-only `train_ratio` values: `6.1845` on all `10` primary runs; `6.0738` to `6.1863` across `6` sensitivity runs; `5.5373` on all `3` deduplicated runs.)*

---

## 5. Preprocessing & Validation Methodology

- **Tree Preprocessing (`build_tree_preprocessor`):** Native `{0, 1}` binary and integer `1..K` ordinal codes preserved without one-hot encoding (`most_frequent` defensive imputation); `BMI`, `MentHlth`, `PhysHlth` preserved unscaled (`median` defensive imputation). Fitted exclusively on `X_train` inside `Pipeline`.
- **Validation Selection & Tie-Breaking:** Selected strictly by highest `val` PR-AUC (tie-breakers: higher `val` ROC-AUC, lower `val` Brier score, shallower `max_depth`, smaller `learning_rate`, `unit` before `train_ratio`, lexicographically largest `config_id`).
- **Validation Results on `primary/C` (`n_val = 37,911`, `spw_train = 6.1845`):**

| Config ID | `scale_pos_weight` | Val PR-AUC | Val ROC-AUC | Val Brier | Fit+Val (s) |
|---|---:|---:|---:|---:|---:|
| `xgb_d3_lr0.05_unweighted` | `1.0000` | `0.435979` | `0.832380` | `0.096394` | `1.33` |
| `xgb_d3_lr0.05_balanced` | `6.1845` | `0.435842` | `0.832417` | `0.175966` | `1.34` |
| `xgb_d3_lr0.1_unweighted` | `1.0000` | `0.437959` | `0.832814` | `0.096281` | `1.27` |
| `xgb_d3_lr0.1_balanced` | `6.1845` | `0.437113` | `0.832459` | `0.175757` | `1.25` |
| **`xgb_d5_lr0.05_unweighted`** | **`1.0000`** | **`0.438082`** | **`0.832801`** | **`0.096249`** | `1.54` |
| `xgb_d5_lr0.05_balanced` | `6.1845` | `0.436698` | `0.832320` | `0.174528` | `1.36` |
| `xgb_d5_lr0.1_unweighted` | `1.0000` | `0.434173` | `0.831564` | `0.096557` | `1.48` |
| `xgb_d5_lr0.1_balanced` | `6.1845` | `0.432604` | `0.830539` | `0.173482` | `1.45` |

---

## 6. Selected Configurations & Validation Thresholds (`All 19 Runs`)

All `19/19` runs satisfied validation `Recall >= 0.75` (`feasible_recall_target = True`, `fallback_applied = False`). `scale_pos_weight=1.0` (`unweighted`) won `12/19` runs, while `train_ratio` (`balanced`) won `7/19` runs (`primary`: `D0`, `A0`, `A`, `C-S2`; `sensitivity`: `A`, `C-S2`; `dedup`: `C`), shifting predicted probability magnitudes (`val` Brier `~0.182–0.239` vs. `~0.096–0.121` unweighted) and corresponding operating thresholds ($\tau^*_{\text{F1}} \in [0.53, 0.65]$, $\tau^*_{\text{screen}} \in [0.44, 0.53]$).

| Split Mode | Exp | Selected Config | `spw` | Val PR-AUC | Val ROC-AUC | Val Brier | $\tau^*_{\text{F1}}$ | Val F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Val Recall ($\tau^*_{\text{screen}}$) | Val Spec ($\tau^*_{\text{screen}}$) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `primary` | `D0` | `xgb_d3_lr0.05_balanced` | `6.1845` | `0.2610` | `0.7137` | `0.2213` | `0.55` | `0.3466` | `0.49` | `0.7527` | `0.5562` |
| `primary` | `A0` | `xgb_d5_lr0.1_balanced` | `6.1845` | `0.1945` | `0.6203` | `0.2394` | `0.53` | `0.2878` | `0.44` | `0.8012` | `0.3431` |
| `primary` | `B0` | `xgb_d3_lr0.1_unweighted` | `1.0000` | `0.4170` | `0.8188` | `0.0985` | `0.25` | `0.4595` | `0.15` | `0.7680` | `0.7196` |
| `primary` | `A` | `xgb_d3_lr0.1_balanced` | `6.1845` | `0.2771` | `0.7286` | `0.2166` | `0.57` | `0.3608` | `0.49` | `0.7544` | `0.5858` |
| `primary` | `B` | `xgb_d3_lr0.1_unweighted` | `1.0000` | `0.4334` | `0.8311` | `0.0966` | `0.24` | `0.4754` | `0.16` | `0.7672` | `0.7408` |
| `primary` | `C` | `xgb_d5_lr0.05_unweighted` | `1.0000` | `0.4381` | `0.8328` | `0.0962` | `0.23` | `0.4768` | `0.16` | `0.7674` | `0.7441` |
| `primary` | `B-S1` | `xgb_d3_lr0.1_unweighted` | `1.0000` | `0.4320` | `0.8298` | `0.0968` | `0.24` | `0.4740` | `0.16` | `0.7642` | `0.7401` |
| `primary` | `C-S1` | `xgb_d3_lr0.1_unweighted` | `1.0000` | `0.4367` | `0.8315` | `0.0965` | `0.23` | `0.4743` | `0.16` | `0.7648` | `0.7430` |
| `primary` | `B-S2` | `xgb_d3_lr0.05_unweighted` | `1.0000` | `0.3997` | `0.8091` | `0.1001` | `0.21` | `0.4478` | `0.15` | `0.7527` | `0.7192` |
| `primary` | `C-S2` | `xgb_d3_lr0.1_balanced` | `6.1845` | `0.4050` | `0.8122` | `0.1835` | `0.61` | `0.4518` | `0.53` | `0.7512` | `0.7267` |
| `sensitivity` | `A` | `xgb_d3_lr0.05_balanced` | `6.0738` | `0.2619` | `0.7166` | `0.2103` | `0.53` | `0.3430` | `0.46` | `0.7522` | `0.5652` |
| `sensitivity` | `B` | `xgb_d3_lr0.05_unweighted` | `1.0000` | `0.4269` | `0.8285` | `0.0973` | `0.23` | `0.4696` | `0.16` | `0.7547` | `0.7440` |
| `sensitivity` | `B-S1` | `xgb_d5_lr0.05_unweighted` | `1.0000` | `0.4294` | `0.8255` | `0.0974` | `0.24` | `0.4654` | `0.15` | `0.7636` | `0.7297` |
| `sensitivity` | `C-S1` | `xgb_d5_lr0.05_unweighted` | `1.0000` | `0.4303` | `0.8298` | `0.0968` | `0.26` | `0.4766` | `0.16` | `0.7560` | `0.7431` |
| `sensitivity` | `B-S2` | `xgb_d3_lr0.1_unweighted` | `1.0000` | `0.4061` | `0.8121` | `0.0979` | `0.23` | `0.4548` | `0.15` | `0.7511` | `0.7261` |
| `sensitivity` | `C-S2` | `xgb_d3_lr0.1_balanced` | `6.1614` | `0.4025` | `0.8110` | `0.1816` | `0.65` | `0.4502` | `0.52` | `0.7518` | `0.7180` |
| `dedup` | `A` | `xgb_d3_lr0.1_unweighted` | `1.0000` | `0.2853` | `0.7064` | `0.1205` | `0.18` | `0.3605` | `0.14` | `0.7719` | `0.5230` |
| `dedup` | `B` | `xgb_d3_lr0.1_unweighted` | `1.0000` | `0.4339` | `0.8119` | `0.1061` | `0.25` | `0.4671` | `0.17` | `0.7501` | `0.7225` |
| `dedup` | `C` | `xgb_d3_lr0.1_balanced` | `5.5373` | `0.4375` | `0.8134` | `0.1830` | `0.61` | `0.4689` | `0.53` | `0.7537` | `0.7208` |

---

## 7. Primary Benchmark Test Results (`mode="primary"`, `n_test = 37,867`, `13.9726%` Pos)

*(Baseline random-guessing PR-AUC = `0.1397`. All `10` primary runs evaluate on identical held-out test records.)*

### Ranking, Calibration & Balanced Operating Point ($\tau^*_{\text{F1}}$)

| Exp | # Feats | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Prec ($\tau^*_{\text{F1}}$) | Recall ($\tau^*_{\text{F1}}$) | Spec ($\tau^*_{\text{F1}}$) | F1 ($\tau^*_{\text{F1}}$) | Bal Acc ($\tau^*_{\text{F1}}$) | Confusion Matrix `[[TN, FP], [FN, TP]]` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `A0` | `5` | `0.1931` | `0.6183` | `0.2398` | `0.53` | `0.1986` | `0.5086` | `0.6666` | `0.2856` | `0.5876` | `[[21716, 10860], [2600, 2691]]` |
| `D0` | `4` | `0.2551` | `0.7045` | `0.2219` | `0.55` | `0.2336` | `0.6137` | `0.6729` | `0.3384` | `0.6433` | `[[21922, 10654], [2044, 3247]]` |
| `A` | `9` | `0.2690` | `0.7192` | `0.2177` | `0.57` | `0.2505` | `0.5948` | `0.7109` | `0.3525` | `0.6529` | `[[23159, 9417], [2144, 3147]]` |
| `B0` | `12` | `0.4225` | `0.8195` | `0.0983` | `0.25` | `0.3921` | `0.5445` | `0.8629` | `0.4559` | `0.7037` | `[[28110, 4466], [2410, 2881]]` |
| `B` | `16` | `0.4346` | `0.8297` | `0.0969` | `0.24` | `0.3889` | `0.6006` | `0.8467` | `0.4721` | `0.7237` | `[[27582, 4994], [2113, 3178]]` |
| `C` | `21` | `0.4383` | `0.8311` | `0.0966` | `0.23` | `0.3799` | `0.6169` | `0.8365` | `0.4702` | `0.7267` | `[[27249, 5327], [2027, 3264]]` |
| `B-S1` | `13` | `0.4323` | `0.8280` | `0.0971` | `0.24` | `0.3883` | `0.5967` | `0.8473` | `0.4704` | `0.7220` | `[[27602, 4974], [2134, 3157]]` |
| `C-S1` | `18` | `0.4351` | `0.8293` | `0.0968` | `0.23` | `0.3811` | `0.6177` | `0.8371` | `0.4713` | `0.7274` | `[[27268, 5308], [2023, 3268]]` |
| `B-S2` | `10` | `0.4013` | `0.8088` | `0.1001` | `0.21` | `0.3541` | `0.6150` | `0.8178` | `0.4494` | `0.7164` | `[[26641, 5935], [2037, 3254]]` |
| `C-S2` | `15` | `0.4054` | `0.8112` | `0.1827` | `0.61` | `0.3461` | `0.6437` | `0.8025` | `0.4502` | `0.7231` | `[[26142, 6434], [1885, 3406]]` |

### High-Sensitivity Screening ($\tau^*_{\text{screen}}$) & Default `0.50` Reference on Test

| Exp | $\tau^*_{\text{screen}}$ | Prec ($\tau^*_{\text{screen}}$) | Recall ($\tau^*_{\text{screen}}$) | Spec ($\tau^*_{\text{screen}}$) | F1 ($\tau^*_{\text{screen}}$) | Bal Acc ($\tau^*_{\text{screen}}$) | Ref `0.50` Recall | Ref `0.50` F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A0` | `0.44` | `0.1654` | `0.8053` | `0.3400` | `0.2744` | `0.5727` | `0.5330` | `0.2828` |
| `D0` | `0.49` | `0.2148` | `0.7430` | `0.5589` | `0.3333` | `0.6509` | `0.7314` | `0.3346` |
| `A` | `0.49` | `0.2242` | `0.7396` | `0.5844` | `0.3441` | `0.6620` | `0.7267` | `0.3459` |
| `B0` | `0.15` | `0.3082` | `0.7600` | `0.7230` | `0.4386` | `0.7415` | `0.1431` | `0.2304` |
| `B` | `0.16` | `0.3216` | `0.7501` | `0.7430` | `0.4502` | `0.7466` | `0.1593` | `0.2505` |
| `C` | `0.16` | `0.3244` | `0.7501` | `0.7463` | `0.4529` | `0.7482` | `0.1642` | `0.2569` |
| `B-S1` | `0.16` | `0.3210` | `0.7475` | `0.7432` | `0.4492` | `0.7454` | `0.1580` | `0.2491` |
| `C-S1` | `0.16` | `0.3230` | `0.7452` | `0.7463` | `0.4507` | `0.7458` | `0.1608` | `0.2529` |
| `B-S2` | `0.15` | `0.3006` | `0.7420` | `0.7196` | `0.4279` | `0.7308` | `0.1230` | `0.2020` |
| `C-S2` | `0.53` | `0.3053` | `0.7403` | `0.7264` | `0.4323` | `0.7334` | `0.7721` | `0.4248` |

**Primary Benchmark Observations (Descriptive, Pre-Statistical-Test):**
- Combined `C` (`L+H+D`) achieved `0.4383` test PR-AUC (`0.8311` ROC-AUC), numerically above `B` (`H+D`, `0.4346`), `A` (`L+D`, `0.2690`), and `D0` (`D`, `0.2551`).
- Healthcare-utilization exclusion (`S1`) changed PR-AUC slightly (`C: 0.4383 -> 0.4351`, `B: 0.4346 -> 0.4323`), whereas removing broader downstream health-status indicators (`S2`) lowered PR-AUC by `~0.033` (`C-S2: 0.4054`, `B-S2: 0.4013`).
- For several runs whose validation screening recall sat just above `0.75` (`D0`, `A`, `B-S1`, `C-S1`, `B-S2`, `C-S2`), frozen $\tau^*_{\text{screen}}$ realized test recalls between `0.7396` and `0.7475`—expected out-of-sample variance confirming zero test threshold leakage.

---

## 8. Own-Signature Sensitivity Results (`mode="sensitivity"`, Descriptive Only)

*(Each sensitivity experiment evaluates a distinct test `row_id` set with zero reduced-signature overlap; results are descriptive only.)*

| Exp | Test Rows | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Test F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Test Recall ($\tau^*_{\text{screen}}$) | Test Spec ($\tau^*_{\text{screen}}$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A` | `39,310` | `0.2757` | `0.7289` | `0.2102` | `0.53` | `0.3580` | `0.46` | `0.7906` | `0.5363` |
| `B` | `37,953` | `0.4454` | `0.8347` | `0.0960` | `0.23` | `0.4782` | `0.16` | `0.7657` | `0.7412` |
| `B-S1` | `37,748` | `0.4297` | `0.8270` | `0.0975` | `0.24` | `0.4746` | `0.15` | `0.7668` | `0.7277` |
| `C-S1` | `37,899` | `0.4413` | `0.8321` | `0.0960` | `0.26` | `0.4779` | `0.16` | `0.7572` | `0.7481` |
| `B-S2` | `37,495` | `0.3925` | `0.8036` | `0.1014` | `0.23` | `0.4402` | `0.15` | `0.7568` | `0.7045` |
| `C-S2` | `37,996` | `0.4009` | `0.8097` | `0.1838` | `0.65` | `0.4499` | `0.52` | `0.7516` | `0.7147` |

Under zero reduced-signature overlap, combined and health-indicator sets (`C-S1 > B-S1`, `C-S2 > B-S2`) retain the same relative ordering over lifestyle-plus-demographics (`A`).

---

## 9. Deduplication Sensitivity Results (`mode="dedup"`, `n_test = 34,416`, `15.2894%` Pos, Descriptive Only)

| Exp | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Test F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Test Recall ($\tau^*_{\text{screen}}$) | Test Spec ($\tau^*_{\text{screen}}$) | Confusion Matrix ($\tau^*_{\text{F1}}$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `A` | `0.2843` | `0.7120` | `0.1202` | `0.18` | `0.3623` | `0.14` | `0.7752` | `0.5261` | `[[19322, 9832], [1923, 3339]]` |
| `B` | `0.4358` | `0.8164` | `0.1055` | `0.25` | `0.4724` | `0.17` | `0.7490` | `0.7264` | `[[24457, 4697], [2182, 3080]]` |
| `C` | `0.4392` | `0.8185` | `0.1809` | `0.61` | `0.4769` | `0.53` | `0.7550` | `0.7226` | `[[23401, 5753], [1813, 3449]]` |

On deduplicated observations (`15.29%` prevalence), `C > B > A` holds (`0.4392 > 0.4358 > 0.2843`).

---

## 10. Limitations & Reproducibility Details

- **No Cross-Family Conclusion Yet:** Formal paired statistical hypothesis testing (stratified paired bootstrap and McNemar's test across Logistic Regression, Random Forest, and XGBoost) and SHAP explainability belong to Phase 3 Steps 5–6.
- **`scale_pos_weight` Calibration Effect:** When `train_ratio` (`~5.54–6.19`) wins slightly on `val` PR-AUC (e.g., `primary/C-S2`, `dedup/C`), Brier score shifts from `~0.10` to `~0.18` because log-odds are offset by `log(n_neg/n_pos)`. Unweighted (`scale_pos_weight=1.0`) models preserve calibrated survey prevalence (`Brier = 0.0966` on `primary/C`).
- **Float32 Native Inference:** `xgboost.XGBClassifier.predict_proba` returns `float32` probabilities internally (`~7` decimal digits), cast to `float64` (`np.asarray(..., dtype=np.float64)`) without 8-decimal rounding so CSV-persisted probabilities reproduce saved `run_summary.json` metrics within `< 1e-13`.
- **Artifact Outputs (`artifacts/phase3/xgboost/`, ignored by Git):**
  - Per-experiment: `validation_configs.json`, `run_summary.json`, `test_predictions.csv`, `model.joblib` (`compress=3`).
  - Summaries: `summary/primary_summary.csv`, `summary/sensitivity_summary.csv`, `summary/dedup_summary.csv`, `summary/all_validation_configs.csv` (`152` rows), `summary/run_manifest.json`.
- **Reproduce Commands:**
  ```powershell
  python -m src.models.xgboost
  pytest -v
  ```
