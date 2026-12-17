# DiaPrevent — Phase 3, Step 3: Random Forest Experiments Report

**Project:** DiaPrevent — AI-Assisted Diabetes Risk Assessment and Preventive Health Platform
**Report File:** `reports/phase3_random_forest_report.md`
**Protocol Reference:** `reports/phase3_modeling_protocol.md`
**Model Family:** Random Forest (`sklearn.ensemble.RandomForestClassifier`)
**Random Seed:** `42`
**Scope Notice:** This report covers the **Random Forest experiments only**. XGBoost, formal multi-family comparisons (paired bootstrap and McNemar's tests), SHAP explainability, and final model-family selection are reserved for subsequent Phase 3 steps. No claim is made here that Random Forest outperforms Logistic Regression or any other model family.

---

## 1. Objective and Scope

This milestone implements and evaluates the non-linear bagged tree ensemble (**Random Forest**) across all `19` approved Phase 3 experiments strictly under `reports/phase3_modeling_protocol.md`:

- Fit tree preprocessing (`build_tree_preprocessor`) and all `8` pre-specified Random Forest configurations exclusively on `train`.
- Select the winning configuration per run solely using validation **PR-AUC** (with deterministic tie-breakers) and select operating thresholds ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$) exclusively on validation probabilities.
- Evaluate each selected pipeline **once** on the locked `test` split without post-test tuning or threshold adjustment.
- **No cross-family claims:** Formal model-family superiority or statistical significance claims are deferred to Phase 3 Step 5.

---

## 2. Dataset and Target Limitations

- **Source:** CDC Diabetes Health Indicators (UCI ID `891`; raw CSV SHA-256 `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`).
- **Target (`Diabetes_binary`):** `0` = no diabetes (`86.07%` primary); `1` = **prediabetes or diabetes** (`13.93%` primary; `15.29%` deduplicated).
- **Scientific Scope Boundaries:**
  - Cross-sectional self-reported U.S. adult (`18+`) BRFSS survey data—models classify current diabetes-related status rather than predicting future diabetes onset.
  - Outputs are research probability estimates, **not** clinical diagnoses and **not** applicable to pediatric populations.

---

## 3. Experiment Coverage (`19` Completed Runs)

1. **Primary Benchmark (`mode="primary"`, `10` runs, shared `37,867`-row test set):** `D0`, `A0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2` (`train = 177,902`, `val = 37,911`, `test = 37,867`; `13.9726%` test prevalence).
2. **Own-Signature Sensitivity (`mode="sensitivity"`, `6` runs, zero reduced-signature overlap):** `A`, `B`, `B-S1`, `C-S1`, `B-S2`, `C-S2` (distinct test sets per experiment; descriptive sensitivity only).
3. **Deduplication Sensitivity (`mode="dedup"`, `3` runs, `dedup_c` split):** `A`, `B`, `C` (`train = 160,642`, `val = 34,416`, `test = 34,416`; `15.2894%` test prevalence; descriptive against `primary`).

---

## 4. Exact Eight Approved Configurations

All `19` experiments evaluated the exact eight Random Forest configurations specified in Section 8 of `reports/phase3_modeling_protocol.md` (`n_estimators=200`, `max_features="sqrt"`, `random_state=42`, `n_jobs=-1`):

| Config ID | `n_estimators` | `max_depth` | `min_samples_leaf` | `class_weight` | `max_features` | `random_state` |
|---|---:|---:|---:|---|---|---:|
| `rf_d10_leaf5_unweighted` | `200` | `10` | `5` | `None` | `"sqrt"` | `42` |
| `rf_d10_leaf5_balanced_sub` | `200` | `10` | `5` | `"balanced_subsample"` | `"sqrt"` | `42` |
| `rf_d10_leaf20_unweighted` | `200` | `10` | `20` | `None` | `"sqrt"` | `42` |
| `rf_d10_leaf20_balanced_sub` | `200` | `10` | `20` | `"balanced_subsample"` | `"sqrt"` | `42` |
| `rf_d16_leaf5_unweighted` | `200` | `16` | `5` | `None` | `"sqrt"` | `42` |
| `rf_d16_leaf5_balanced_sub` | `200` | `16` | `5` | `"balanced_subsample"` | `"sqrt"` | `42` |
| `rf_d16_leaf20_unweighted` | `200` | `16` | `20` | `None` | `"sqrt"` | `42` |
| `rf_d16_leaf20_balanced_sub` | `200` | `16` | `20` | `"balanced_subsample"` | `"sqrt"` | `42` |

---

## 5. Preprocessing & Training Methodology

- **Tree Preprocessing (`build_tree_preprocessor`):** Wrapped inside `sklearn.pipeline.Pipeline([("preprocessor", ...), ("model", RandomForestClassifier(...))])`.
  - Binary (`{0, 1}`) and ordinal (`GenHlth`, `Age`, `Education`, `Income`) features use defensive `SimpleImputer(strategy="most_frequent")` and **preserve native integer codes** without one-hot encoding.
  - Numerical count/anthropometric features (`BMI`, `MentHlth`, `PhysHlth`) use defensive `SimpleImputer(strategy="median")` with **no scaling**.
- **Leakage Control:** `load_experiment_splits` excluded all tracking identifiers (`row_id`, `source_row_id`, `dedup_row_id`, `group_id`, `ID`). All transformers and forests were fitted exclusively on `(X_train, y_train)`.
- **Validation Selection & Tie-Breaking:** Selected strictly by highest `val` PR-AUC (tie-breakers: higher `val` ROC-AUC, lower `val` Brier score, shallower `max_depth`, larger `min_samples_leaf`, `class_weight=None` before `"balanced_subsample"`, lexicographically largest `config_id`).
- **Validation Behavior on `primary/C` (`n_val = 37,911`):**

| Config ID | Val PR-AUC | Val ROC-AUC | Val Brier | Fit+Val (s) |
|---|---:|---:|---:|---:|
| `rf_d10_leaf5_unweighted` | `0.428686` | `0.828171` | `0.097544` | `14.16` |
| `rf_d10_leaf5_balanced_sub` | `0.426252` | `0.828855` | `0.171515` | `17.69` |
| `rf_d10_leaf20_unweighted` | `0.428128` | `0.828317` | `0.097565` | `14.44` |
| `rf_d10_leaf20_balanced_sub` | `0.426435` | `0.828824` | `0.173294` | `17.94` |
| `rf_d16_leaf5_unweighted` | `0.429174` | `0.828603` | `0.097106` | `27.46` |
| `rf_d16_leaf5_balanced_sub` | `0.423501` | `0.827160` | `0.148525` | `21.34` |
| **`rf_d16_leaf20_unweighted`** | **`0.431348`** | **`0.829749`** | **`0.097032`** | `17.43` |
| `rf_d16_leaf20_balanced_sub` | `0.428618` | `0.829837` | `0.163608` | `20.13` |

---

## 6. Selected Configurations & Validation Thresholds (`All 19 Runs`)

All `19/19` runs satisfied the screening sensitivity constraint on validation (`Recall >= 0.75`, `feasible_recall_target = True`, `fallback_applied = False`). `class_weight=None` won `14/19` runs (all primary health-indicator tracks), while `"balanced_subsample"` won `5/19` runs (`primary/D0`, `primary/A0`, `sensitivity/A`, `sensitivity/C-S1`, `dedup/A`), visibly shifting probability scales (`val` Brier `~0.163–0.239` vs. `~0.097–0.111` unweighted) and optimal cutoffs (`tau_f1 = 0.52–0.64`, `tau_screen = 0.44–0.50`).

| Split Mode | Exp | Selected Config | Val PR-AUC | Val ROC-AUC | Val Brier | $\tau^*_{\text{F1}}$ | Val F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Val Recall ($\tau^*_{\text{screen}}$) | Val Spec ($\tau^*_{\text{screen}}$) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `primary` | `D0` | `rf_d10_leaf20_balanced_sub` | `0.2562` | `0.7104` | `0.2199` | `0.56` | `0.3447` | `0.49` | `0.7544` | `0.5521` |
| `primary` | `A0` | `rf_d10_leaf20_balanced_sub` | `0.1945` | `0.6202` | `0.2394` | `0.53` | `0.2878` | `0.44` | `0.8012` | `0.3427` |
| `primary` | `B0` | `rf_d10_leaf5_unweighted` | `0.4146` | `0.8177` | `0.0988` | `0.24` | `0.4587` | `0.15` | `0.7688` | `0.7169` |
| `primary` | `A` | `rf_d10_leaf5_unweighted` | `0.2760` | `0.7274` | `0.1108` | `0.18` | `0.3587` | `0.13` | `0.7720` | `0.5619` |
| `primary` | `B` | `rf_d16_leaf20_unweighted` | `0.4280` | `0.8283` | `0.0972` | `0.24` | `0.4709` | `0.16` | `0.7714` | `0.7320` |
| `primary` | `C` | `rf_d16_leaf20_unweighted` | `0.4313` | `0.8297` | `0.0970` | `0.23` | `0.4731` | `0.17` | `0.7587` | `0.7469` |
| `primary` | `B-S1` | `rf_d16_leaf20_unweighted` | `0.4271` | `0.8275` | `0.0973` | `0.23` | `0.4703` | `0.16` | `0.7682` | `0.7315` |
| `primary` | `C-S1` | `rf_d16_leaf20_unweighted` | `0.4297` | `0.8290` | `0.0971` | `0.24` | `0.4715` | `0.17` | `0.7546` | `0.7493` |
| `primary` | `B-S2` | `rf_d10_leaf20_unweighted` | `0.3928` | `0.8063` | `0.1007` | `0.21` | `0.4449` | `0.15` | `0.7659` | `0.7024` |
| `primary` | `C-S2` | `rf_d16_leaf20_unweighted` | `0.3982` | `0.8088` | `0.1003` | `0.21` | `0.4498` | `0.15` | `0.7697` | `0.7018` |
| `sensitivity` | `A` | `rf_d10_leaf20_balanced_sub` | `0.2616` | `0.7163` | `0.2079` | `0.53` | `0.3428` | `0.45` | `0.7754` | `0.5421` |
| `sensitivity` | `B` | `rf_d16_leaf20_unweighted` | `0.4232` | `0.8262` | `0.0976` | `0.22` | `0.4680` | `0.16` | `0.7672` | `0.7337` |
| `sensitivity` | `B-S1` | `rf_d16_leaf20_unweighted` | `0.4256` | `0.8225` | `0.0978` | `0.22` | `0.4599` | `0.15` | `0.7684` | `0.7184` |
| `sensitivity` | `C-S1` | `rf_d16_leaf20_balanced_sub` | `0.4242` | `0.8273` | `0.1632` | `0.64` | `0.4673` | `0.50` | `0.7513` | `0.7411` |
| `sensitivity` | `B-S2` | `rf_d10_leaf5_unweighted` | `0.4029` | `0.8105` | `0.0983` | `0.22` | `0.4529` | `0.15` | `0.7640` | `0.7102` |
| `sensitivity` | `C-S2` | `rf_d10_leaf20_unweighted` | `0.4026` | `0.8081` | `0.0993` | `0.23` | `0.4511` | `0.15` | `0.7693` | `0.6958` |
| `dedup` | `A` | `rf_d10_leaf5_balanced_sub` | `0.2836` | `0.7039` | `0.2184` | `0.52` | `0.3586` | `0.48` | `0.7531` | `0.5370` |
| `dedup` | `B` | `rf_d10_leaf20_unweighted` | `0.4258` | `0.8082` | `0.1069` | `0.23` | `0.4657` | `0.17` | `0.7531` | `0.7136` |
| `dedup` | `C` | `rf_d16_leaf20_unweighted` | `0.4288` | `0.8102` | `0.1065` | `0.24` | `0.4696` | `0.17` | `0.7548` | `0.7104` |

---

## 7. Primary Benchmark Test Results (`mode="primary"`, `n_test = 37,867`, `13.9726%` Pos)

*(Baseline random-guessing PR-AUC = `0.1397`. All `10` primary runs evaluate on identical held-out test records.)*

### Ranking, Calibration & Balanced Operating Point ($\tau^*_{\text{F1}}$)

| Exp | # Feats | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Prec ($\tau^*_{\text{F1}}$) | Recall ($\tau^*_{\text{F1}}$) | Spec ($\tau^*_{\text{F1}}$) | F1 ($\tau^*_{\text{F1}}$) | Bal Acc ($\tau^*_{\text{F1}}$) | Confusion Matrix `[[TN, FP], [FN, TP]]` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `A0` | `5` | `0.1931` | `0.6185` | `0.2397` | `0.53` | `0.1986` | `0.5086` | `0.6666` | `0.2856` | `0.5876` | `[[21716, 10860], [2600, 2691]]` |
| `D0` | `4` | `0.2531` | `0.7022` | `0.2202` | `0.56` | `0.2369` | `0.5704` | `0.7015` | `0.3347` | `0.6360` | `[[22852, 9724], [2273, 3018]]` |
| `A` | `9` | `0.2665` | `0.7175` | `0.1117` | `0.18` | `0.2506` | `0.5812` | `0.7178` | `0.3502` | `0.6495` | `[[23382, 9194], [2216, 3075]]` |
| `B0` | `12` | `0.4222` | `0.8191` | `0.0985` | `0.24` | `0.3816` | `0.5678` | `0.8505` | `0.4564` | `0.7091` | `[[27707, 4869], [2287, 3004]]` |
| `B` | `16` | `0.4332` | `0.8278` | `0.0972` | `0.24` | `0.3875` | `0.5938` | `0.8475` | `0.4690` | `0.7207` | `[[27609, 4967], [2149, 3142]]` |
| `C` | `21` | `0.4359` | `0.8293` | `0.0970` | `0.23` | `0.3819` | `0.6209` | `0.8368` | `0.4729` | `0.7288` | `[[27260, 5316], [2006, 3285]]` |
| `B-S1` | `13` | `0.4312` | `0.8266` | `0.0973` | `0.23` | `0.3775` | `0.6165` | `0.8348` | `0.4682` | `0.7257` | `[[27196, 5380], [2029, 3262]]` |
| `C-S1` | `18` | `0.4350` | `0.8280` | `0.0971` | `0.24` | `0.3883` | `0.5931` | `0.8483` | `0.4693` | `0.7207` | `[[27633, 4943], [2153, 3138]]` |
| `B-S2` | `10` | `0.4002` | `0.8081` | `0.1003` | `0.21` | `0.3508` | `0.6124` | `0.8159` | `0.4461` | `0.7141` | `[[26580, 5996], [2051, 3240]]` |
| `C-S2` | `15` | `0.4036` | `0.8096` | `0.1001` | `0.21` | `0.3504` | `0.6269` | `0.8112` | `0.4495` | `0.7191` | `[[26427, 6149], [1974, 3317]]` |

### High-Sensitivity Screening ($\tau^*_{\text{screen}}$) & Default `0.50` Reference on Test

| Exp | $\tau^*_{\text{screen}}$ | Prec ($\tau^*_{\text{screen}}$) | Recall ($\tau^*_{\text{screen}}$) | Spec ($\tau^*_{\text{screen}}$) | F1 ($\tau^*_{\text{screen}}$) | Bal Acc ($\tau^*_{\text{screen}}$) | Ref `0.50` Recall | Ref `0.50` F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A0` | `0.44` | `0.1653` | `0.8055` | `0.3395` | `0.2743` | `0.5725` | `0.5330` | `0.2828` |
| `D0` | `0.49` | `0.2137` | `0.7471` | `0.5534` | `0.3323` | `0.6503` | `0.7352` | `0.3340` |
| `A` | `0.13` | `0.2189` | `0.7566` | `0.5615` | `0.3396` | `0.6591` | `0.0002` | `0.0004` |
| `B0` | `0.15` | `0.3066` | `0.7617` | `0.7202` | `0.4372` | `0.7409` | `0.1081` | `0.1844` |
| `B` | `0.16` | `0.3170` | `0.7583` | `0.7347` | `0.4471` | `0.7465` | `0.1246` | `0.2063` |
| `C` | `0.17` | `0.3246` | `0.7411` | `0.7496` | `0.4515` | `0.7453` | `0.1134` | `0.1919` |
| `B-S1` | `0.16` | `0.3160` | `0.7560` | `0.7342` | `0.4457` | `0.7451` | `0.1240` | `0.2059` |
| `C-S1` | `0.17` | `0.3258` | `0.7399` | `0.7514` | `0.4524` | `0.7456` | `0.1198` | `0.2007` |
| `B-S2` | `0.15` | `0.2942` | `0.7569` | `0.7051` | `0.4237` | `0.7310` | `0.0803` | `0.1415` |
| `C-S2` | `0.15` | `0.2924` | `0.7579` | `0.7021` | `0.4220` | `0.7300` | `0.0818` | `0.1440` |

**Primary Benchmark Observations (Descriptive, Pre-Statistical-Test):**
- Combined features `C` (`L+H+D`) achieved `0.4359` test PR-AUC (`0.8293` ROC-AUC), numerically above `B` (`H+D`, `0.4332`), `A` (`L+D`, `0.2665`), and `D0` (`D`, `0.2531`).
- Healthcare-utilization exclusion (`S1`) changed PR-AUC minimally (`C: 0.4359 -> 0.4350`, `B: 0.4332 -> 0.4312`), whereas removing broader downstream health-status indicators (`S2`) decreased PR-AUC by `~0.032–0.033` (`C-S2: 0.4036`, `B-S2: 0.4002`).
- In three primary runs (`D0`, `C`, `C-S1`), realized test recall at frozen $\tau^*_{\text{screen}}$ dipped slightly below `0.75` (`0.7471`, `0.7411`, `0.7399`) despite meeting `Recall >= 0.75` on validation (`0.7544`, `0.7587`, `0.7546`), reflecting expected out-of-sample variance from un-tuned test evaluation.

---

## 8. Own-Signature Sensitivity Results (`mode="sensitivity"`, Descriptive Only)

*(Each run uses its own zero-overlap signature split and distinct test set; no paired comparisons are made across runs or against `primary`.)*

| Exp | Test Rows | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Test F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Test Recall ($\tau^*_{\text{screen}}$) | Test Spec ($\tau^*_{\text{screen}}$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A` | `39,310` | `0.2763` | `0.7284` | `0.2085` | `0.53` | `0.3565` | `0.45` | `0.7960` | `0.5276` |
| `B` | `37,953` | `0.4455` | `0.8328` | `0.0962` | `0.22` | `0.4743` | `0.16` | `0.7738` | `0.7293` |
| `B-S1` | `37,748` | `0.4266` | `0.8250` | `0.0979` | `0.22` | `0.4704` | `0.15` | `0.7708` | `0.7163` |
| `C-S1` | `37,899` | `0.4379` | `0.8286` | `0.1615` | `0.64` | `0.4749` | `0.50` | `0.7542` | `0.7493` |
| `B-S2` | `37,495` | `0.3875` | `0.8012` | `0.1018` | `0.22` | `0.4371` | `0.15` | `0.7693` | `0.6869` |
| `C-S2` | `37,996` | `0.3965` | `0.8063` | `0.1007` | `0.23` | `0.4465` | `0.15` | `0.7699` | `0.6910` |

Across unseen feature combinations (`mode="sensitivity"`), health-indicator and combined groups (`C-S1 > B-S1`, `C-S2 > B-S2`) preserve the same qualitative ranking over lifestyle-plus-demographics (`A`).

---

## 9. Deduplication Sensitivity Results (`mode="dedup"`, `n_test = 34,416`, `15.2894%` Pos, Descriptive Only)

| Exp | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Test F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Test Recall ($\tau^*_{\text{screen}}$) | Test Spec ($\tau^*_{\text{screen}}$) | Confusion Matrix ($\tau^*_{\text{F1}}$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `A` | `0.2813` | `0.7098` | `0.2171` | `0.52` | `0.3597` | `0.48` | `0.7643` | `0.5378` | `[[18037, 11117], [1670, 3592]]` |
| `B` | `0.4305` | `0.8137` | `0.1062` | `0.23` | `0.4741` | `0.17` | `0.7575` | `0.7145` | `[[23868, 5286], [1985, 3277]]` |
| `C` | `0.4356` | `0.8165` | `0.1057` | `0.24` | `0.4767` | `0.17` | `0.7649` | `0.7130` | `[[24120, 5034], [2040, 3222]]` |

On exact `(X, y)` deduplicated observations (`15.29%` prevalence), Random Forest retains the exact ordering `C > B > A` (`0.4356 > 0.4305 > 0.2813`).

---

## 10. Limitations & Reproducibility Details

- **No Cross-Family Conclusion Yet:** XGBoost (Step 4) and formal paired statistical tests across all three model families (Step 5) have not yet been executed; Random Forest is not claimed superior to Logistic Regression.
- **Imbalance Weighting Calibration Trade-off:** Selecting `"balanced_subsample"` when it ties/wins on validation PR-AUC (e.g., `D0`, `A0`, `sensitivity/C-S1`, `dedup/A`) noticeably increases Brier score by shifting probability estimates upward; calibration curves will be inspected in later steps.
- **Tree Regularization Observations:** `min_samples_leaf=20` consistently outperformed `min_samples_leaf=5` across deeper (`max_depth=16`) trees on `primary/B`, `primary/C`, `primary/B-S1`, `primary/C-S1`, and `primary/C-S2`, curbing tree variance on survey noise.
- **Runtime Environment (`run_manifest.json`):** Python `3.11.15`, scikit-learn `1.9.1`, NumPy `2.4.6`, pandas `3.1.2`, joblib `1.6.0`.
- **Artifact Outputs (`artifacts/phase3/random_forest/`, ignored by Git):**
  - Per-experiment: `validation_configs.json` (`8` configs), `run_summary.json`, `test_predictions.csv` (full float64 `y_prob` aligned by `row_id` / `dedup_row_id`+`source_row_id`), and `model.joblib` (`compress=3`).
  - Summaries: `summary/primary_summary.csv`, `summary/sensitivity_summary.csv`, `summary/dedup_summary.csv`, `summary/all_validation_configs.csv`, `summary/run_manifest.json`.
- **Reproduce Commands:**
  ```powershell
  python -m src.models.random_forest
  pytest -v
  ```
