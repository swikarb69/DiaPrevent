# DiaPrevent — Phase 3, Step 2: Logistic Regression Baseline Report

**Project:** DiaPrevent — AI-Assisted Diabetes Risk Assessment and Preventive Health Platform
**Report File:** `reports/phase3_logistic_regression_report.md`
**Protocol Reference:** `reports/phase3_modeling_protocol.md`
**Model Family:** Logistic Regression (`sklearn.linear_model.LogisticRegression`)
**Random Seed:** `42`
**Scope Notice:** This report covers the **Logistic Regression baseline only**. Random Forest, XGBoost, SHAP explanations, and paired statistical hypothesis tests are reserved for later Phase 3 steps.

---

## 1. Objective and Scope

This milestone implements and evaluates the interpretable linear baseline (**Logistic Regression**) across all approved Phase 3 experiment tracks strictly under the pre-registered research protocol:

- Fit and tune strictly on `train` / `val` partitions using only the eight pre-specified configurations.
- Select operating thresholds ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$) exclusively on validation probabilities.
- Evaluate each selected pipeline **once** on the locked `test` set without post-test modifications.
- **No model-family claims:** Logistic Regression is not claimed to be the best overall model because Random Forest and XGBoost have not yet been evaluated.

---

## 2. Dataset and Target Limitations

- **Source:** CDC Diabetes Health Indicators (UCI ID `891`, raw SHA-256 `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`).
- **Target (`Diabetes_binary`):** `0` = no diabetes (`86.07%` primary); `1` = **prediabetes or diabetes** (`13.93%` primary; `15.29%` deduplicated).
- **Scientific Scope Boundaries:**
  - Cross-sectional self-reported U.S. adult (`18+`) survey data—models classify current diabetes-related status rather than predicting future diabetes onset.
  - Outputs are research probability estimates, **not** clinical diagnoses and **not** applicable to pediatric populations.

---

## 3. Experiment Coverage (`19` Completed Runs)

1. **Primary Benchmark (`mode="primary"`, `10` experiments, shared `37,867`-row test set):** `D0`, `A0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2` (`train = 177,902`, `val = 37,911`, `test = 37,867`).
2. **Own-Signature Sensitivity (`mode="sensitivity"`, `6` experiments, zero reduced-signature overlap):** `A`, `B`, `B-S1`, `C-S1`, `B-S2`, `C-S2` (distinct test sets per experiment; descriptive sensitivity only).
3. **Deduplication Sensitivity (`mode="dedup"`, `3` experiments, `dedup_c` split):** `A`, `B`, `C` (`train = 160,642`, `val = 34,416`, `test = 34,416`; `15.29%` positive prevalence; descriptive sensitivity against `primary`).

---

## 4. Exact Eight Approved Configurations

All `19` experiments evaluated the exact eight configurations from Section 8 of `reports/phase3_modeling_protocol.md` (`solver="lbfgs"`, `max_iter=1000`, `random_state=42`, standard linear preprocessing):

| Config ID | `C` (Inverse Regularization) | `class_weight` | `solver` | `max_iter` | `random_state` |
|---|---:|---|---|---:|---:|
| `lr_c0.01_unweighted` | `0.01` | `None` | `lbfgs` | `1000` | `42` |
| `lr_c0.01_balanced` | `0.01` | `"balanced"` | `lbfgs` | `1000` | `42` |
| `lr_c0.1_unweighted` | `0.1` | `None` | `lbfgs` | `1000` | `42` |
| `lr_c0.1_balanced` | `0.1` | `"balanced"` | `lbfgs` | `1000` | `42` |
| `lr_c1.0_unweighted` | `1.0` | `None` | `lbfgs` | `1000` | `42` |
| `lr_c1.0_balanced` | `1.0` | `"balanced"` | `lbfgs` | `1000` | `42` |
| `lr_c10.0_unweighted` | `10.0` | `None` | `lbfgs` | `1000` | `42` |
| `lr_c10.0_balanced` | `10.0` | `"balanced"` | `lbfgs` | `1000` | `42` |

---

## 5. Preprocessing Methodology

Each configuration was wrapped inside `sklearn.pipeline.Pipeline([("preprocessor", build_linear_preprocessor(...)), ("model", LogisticRegression(...))])`:

- **Binary indicators (`{0, 1}`):** `SimpleImputer(strategy="most_frequent")` passthrough.
- **Ordinal variables (`GenHlth`, `Age`, `Education`, `Income`):** `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(categories=ORDINAL_CATEGORIES, handle_unknown="ignore", sparse_output=False)`.
- **Numerical variables (`BMI`, `MentHlth`, `PhysHlth`):** `SimpleImputer(strategy="median")` + `StandardScaler()`.
- **Leakage Control:** `load_experiment_splits` excluded all tracking identifiers (`row_id`, `source_row_id`, `dedup_row_id`, `group_id`, `ID`). Transformers were fitted exclusively on `X_train` and applied without refitting to `X_val` and `X_test`.

---

## 6. Training and Validation Methodology

1. All `8` configurations were fitted on `X_train`, `y_train` and scored on `X_val` (`y_prob_val = predict_proba(X_val)[:, 1]`).
2. Winning configurations were selected strictly by **highest validation PR-AUC** (tie-breakers: higher validation ROC-AUC, lower validation Brier score, smaller `C`, unweighted before balanced).
3. **Example Validation Behavior (`primary/C`, `n_val = 37,911`):**
   - `lr_c0.1_unweighted` achieved `val PR-AUC = 0.415504`, `val ROC-AUC = 0.827083`, `val Brier = 0.097922`.
   - `lr_c0.1_balanced` achieved `val PR-AUC = 0.412970`, `val ROC-AUC = 0.827600`, `val Brier = 0.177284`.
   - Across **all `19` experiments**, unweighted configurations (`class_weight=None`) consistently outperformed `class_weight="balanced"` on validation PR-AUC and Brier calibration, so `class_weight=None` was selected in `19/19` runs.
4. Every selected model converged cleanly (`n_iter_` between `15` and `50`, well below `max_iter=1000`).

---

## 7. Selected Configurations & Validation Thresholds (`All 19 Runs`)

All `19` runs satisfied the screening sensitivity constraint (`Recall >= 0.75` on `val`, `feasible_recall_target = True`, `fallback_applied = False`).

| Split Mode | Exp | Selected Config | `n_iter` | Val PR-AUC | Val ROC-AUC | Val Brier | $\tau^*_{\text{F1}}$ | Val F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Val Spec ($\tau^*_{\text{screen}}$) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `primary` | `D0` | `lr_c0.01_unweighted` | `28` | `0.2556` | `0.7098` | `0.1125` | `0.16` | `0.3426` | `0.13` | `0.5546` |
| `primary` | `A0` | `lr_c0.01_unweighted` | `15` | `0.1951` | `0.6211` | `0.1175` | `0.14` | `0.2876` | `0.10` | `0.0537` |
| `primary` | `B0` | `lr_c1.0_unweighted` | `33` | `0.3983` | `0.8127` | `0.1000` | `0.20` | `0.4514` | `0.14` | `0.7170` |
| `primary` | `A` | `lr_c1.0_unweighted` | `25` | `0.2686` | `0.7235` | `0.1114` | `0.17` | `0.3569` | `0.13` | `0.5776` |
| `primary` | `B` | `lr_c10.0_unweighted` | `41` | `0.4115` | `0.8255` | `0.0983` | `0.21` | `0.4662` | `0.15` | `0.7323` |
| `primary` | `C` | `lr_c0.1_unweighted` | `50` | `0.4155` | `0.8271` | `0.0979` | `0.21` | `0.4676` | `0.15` | `0.7328` |
| `primary` | `B-S1` | `lr_c0.1_unweighted` | `37` | `0.4100` | `0.8245` | `0.0984` | `0.21` | `0.4659` | `0.15` | `0.7338` |
| `primary` | `C-S1` | `lr_c0.1_unweighted` | `41` | `0.4140` | `0.8260` | `0.0981` | `0.21` | `0.4660` | `0.15` | `0.7337` |
| `primary` | `B-S2` | `lr_c10.0_unweighted` | `37` | `0.3776` | `0.8025` | `0.1020` | `0.20` | `0.4389` | `0.14` | `0.6993` |
| `primary` | `C-S2` | `lr_c10.0_unweighted` | `43` | `0.3833` | `0.8053` | `0.1015` | `0.19` | `0.4432` | `0.14` | `0.7026` |
| `sensitivity` | `A` | `lr_c10.0_unweighted` | `29` | `0.2554` | `0.7110` | `0.1084` | `0.16` | `0.3389` | `0.12` | `0.5528` |
| `sensitivity` | `B` | `lr_c0.1_unweighted` | `35` | `0.4051` | `0.8230` | `0.0989` | `0.22` | `0.4635` | `0.15` | `0.7346` |
| `sensitivity` | `B-S1` | `lr_c10.0_unweighted` | `34` | `0.4056` | `0.8183` | `0.0992` | `0.22` | `0.4558` | `0.14` | `0.7184` |
| `sensitivity` | `C-S1` | `lr_c0.1_unweighted` | `44` | `0.4064` | `0.8231` | `0.0986` | `0.24` | `0.4652` | `0.15` | `0.7334` |
| `sensitivity` | `B-S2` | `lr_c10.0_unweighted` | `33` | `0.3829` | `0.8048` | `0.0998` | `0.23` | `0.4415` | `0.14` | `0.7076` |
| `sensitivity` | `C-S2` | `lr_c10.0_unweighted` | `48` | `0.3801` | `0.8031` | `0.1005` | `0.22` | `0.4411` | `0.14` | `0.7055` |
| `dedup` | `A` | `lr_c0.1_unweighted` | `27` | `0.2750` | `0.7020` | `0.1211` | `0.17` | `0.3584` | `0.14` | `0.5258` |
| `dedup` | `B` | `lr_c0.1_unweighted` | `41` | `0.4148` | `0.8057` | `0.1076` | `0.23` | `0.4618` | `0.15` | `0.6921` |
| `dedup` | `C` | `lr_c0.1_unweighted` | `41` | `0.4193` | `0.8072` | `0.1072` | `0.23` | `0.4657` | `0.15` | `0.6941` |

---

## 8. Primary Benchmark Test Results (`mode="primary"`, `n_test = 37,867`, `13.9726%` Pos)

*(Baseline random-guessing PR-AUC = `0.1397`. All 10 experiments share identical test observations.)*

### Ranking, Calibration & Balanced Operating Point ($\tau^*_{\text{F1}}$)

| Exp | # Feats | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Prec ($\tau^*_{\text{F1}}$) | Recall ($\tau^*_{\text{F1}}$) | Spec ($\tau^*_{\text{F1}}$) | F1 ($\tau^*_{\text{F1}}$) | Bal Acc ($\tau^*_{\text{F1}}$) | Confusion Matrix `[[TN, FP], [FN, TP]]` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `A0` | `5` | `0.1914` | `0.6187` | `0.1177` | `0.14` | `0.1989` | `0.5086` | `0.6673` | `0.2860` | `0.5879` | `[[21737, 10839], [2600, 2691]]` |
| `D0` | `4` | `0.2486` | `0.7006` | `0.1132` | `0.16` | `0.2322` | `0.5891` | `0.6836` | `0.3331` | `0.6363` | `[[22268, 10308], [2174, 3117]]` |
| `A` | `9` | `0.2623` | `0.7141` | `0.1122` | `0.17` | `0.2483` | `0.5749` | `0.7173` | `0.3468` | `0.6461` | `[[23368, 9208], [2249, 3042]]` |
| `B0` | `12` | `0.4037` | `0.8135` | `0.0997` | `0.20` | `0.3537` | `0.6199` | `0.8160` | `0.4504` | `0.7180` | `[[26583, 5993], [2011, 3280]]` |
| `B` | `16` | `0.4131` | `0.8234` | `0.0985` | `0.21` | `0.3661` | `0.6288` | `0.8232` | `0.4628` | `0.7260` | `[[26816, 5760], [1964, 3327]]` |
| `C` | `21` | `0.4159` | `0.8248` | `0.0983` | `0.21` | `0.3666` | `0.6290` | `0.8235` | `0.4633` | `0.7263` | `[[26827, 5749], [1963, 3328]]` |
| `B-S1` | `13` | `0.4113` | `0.8219` | `0.0987` | `0.21` | `0.3655` | `0.6245` | `0.8239` | `0.4611` | `0.7242` | `[[26840, 5736], [1987, 3304]]` |
| `C-S1` | `18` | `0.4140` | `0.8232` | `0.0985` | `0.21` | `0.3659` | `0.6265` | `0.8236` | `0.4620` | `0.7251` | `[[26830, 5746], [1976, 3315]]` |
| `B-S2` | `10` | `0.3833` | `0.8030` | `0.1016` | `0.20` | `0.3413` | `0.6144` | `0.8074` | `0.4388` | `0.7109` | `[[26302, 6274], [2040, 3251]]` |
| `C-S2` | `15` | `0.3870` | `0.8053` | `0.1012` | `0.19` | `0.3366` | `0.6409` | `0.7948` | `0.4414` | `0.7179` | `[[25893, 6683], [1900, 3391]]` |

### High-Sensitivity Screening ($\tau^*_{\text{screen}}$) & Default `0.50` Reference on Test

| Exp | $\tau^*_{\text{screen}}$ | Prec ($\tau^*_{\text{screen}}$) | Recall ($\tau^*_{\text{screen}}$) | Spec ($\tau^*_{\text{screen}}$) | F1 ($\tau^*_{\text{screen}}$) | Bal Acc ($\tau^*_{\text{screen}}$) | Ref `0.50` Recall | Ref `0.50` F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A0` | `0.10` | `0.1436` | `0.9820` | `0.0487` | `0.2506` | `0.5154` | `0.0000` | `0.0000` |
| `D0` | `0.13` | `0.2121` | `0.7356` | `0.5563` | `0.3293` | `0.6459` | `0.0000` | `0.0000` |
| `A` | `0.13` | `0.2209` | `0.7386` | `0.5769` | `0.3401` | `0.6577` | `0.0013` | `0.0026` |
| `B0` | `0.14` | `0.3037` | `0.7507` | `0.7205` | `0.4325` | `0.7356` | `0.1370` | `0.2207` |
| `B` | `0.15` | `0.3168` | `0.7509` | `0.7369` | `0.4456` | `0.7439` | `0.1478` | `0.2339` |
| `C` | `0.15` | `0.3173` | `0.7507` | `0.7376` | `0.4460` | `0.7442` | `0.1537` | `0.2419` |
| `B-S1` | `0.15` | `0.3166` | `0.7483` | `0.7377` | `0.4450` | `0.7430` | `0.1453` | `0.2309` |
| `C-S1` | `0.15` | `0.3172` | `0.7479` | `0.7385` | `0.4455` | `0.7432` | `0.1503` | `0.2373` |
| `B-S2` | `0.14` | `0.2905` | `0.7535` | `0.7011` | `0.4194` | `0.7273` | `0.1036` | `0.1740` |
| `C-S2` | `0.14` | `0.2924` | `0.7528` | `0.7041` | `0.4212` | `0.7284` | `0.1077` | `0.1794` |

**Primary Benchmark Observations (Descriptive, Pre-Statistical-Test):**
- Default `0.50` thresholds miss `84.6%–100.0%` of positive cases (`0.0000` recall on `A0`/`D0`, `0.1537` on `C`), confirming why validation-selected thresholds are essential.
- Across all linear primary runs, `C` (`L+H+D`, `0.4159` PR-AUC) is numerically higher than `B` (`H+D`, `0.4131`), while both substantially exceed `A` (`L+D`, `0.2623`) and `D0` (`0.2486`).
- Removing healthcare-utilization indicators (`S1`) yields minimal change (`C: 0.4159 -> 0.4140`, `B: 0.4131 -> 0.4113`), whereas removing downstream functional/general health (`S2`) lowers PR-AUC by `~0.027–0.030` (`C-S2: 0.3870`, `B-S2: 0.3833`).

---

## 9. Own-Signature Sensitivity Results (`mode="sensitivity"`, Descriptive Only)

*(Each run uses its own zero-overlap signature split and distinct test set; no paired comparisons are made across runs or against `primary`.)*

| Exp | Test Rows | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Test F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Test Recall ($\tau^*_{\text{screen}}$) | Test Spec ($\tau^*_{\text{screen}}$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A` | `39,310` | `0.2685` | `0.7254` | `0.1090` | `0.16` | `0.3558` | `0.12` | `0.7749` | `0.5526` |
| `B` | `37,953` | `0.4250` | `0.8281` | `0.0975` | `0.22` | `0.4695` | `0.15` | `0.7623` | `0.7323` |
| `B-S1` | `37,748` | `0.4110` | `0.8211` | `0.0990` | `0.22` | `0.4624` | `0.14` | `0.7678` | `0.7170` |
| `C-S1` | `37,899` | `0.4155` | `0.8243` | `0.0980` | `0.24` | `0.4654` | `0.15` | `0.7542` | `0.7389` |
| `B-S2` | `37,495` | `0.3755` | `0.7969` | `0.1030` | `0.23` | `0.4297` | `0.14` | `0.7515` | `0.6967` |
| `C-S2` | `37,996` | `0.3819` | `0.8036` | `0.1015` | `0.22` | `0.4424` | `0.14` | `0.7580` | `0.7019` |

All reduced-signature generalization splits preserve the same substantive pattern (`C-S1 > B-S1`, `C-S2 > B-S2`, health indicators strongly outperforming `A`, and `S2` exclusion accounting for the main sensitivity drop).

---

## 10. Deduplication Sensitivity Results (`mode="dedup"`, `n_test = 34,416`, `15.2894%` Pos, Descriptive Only)

| Exp | Test PR-AUC | Test ROC-AUC | Test Brier | $\tau^*_{\text{F1}}$ | Test F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Test Recall ($\tau^*_{\text{screen}}$) | Test Spec ($\tau^*_{\text{screen}}$) | Confusion Matrix ($\tau^*_{\text{F1}}$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `A` | `0.2769` | `0.7058` | `0.1208` | `0.17` | `0.3561` | `0.14` | `0.7683` | `0.5262` | `[[18981, 10173], [1919, 3343]]` |
| `B` | `0.4136` | `0.8105` | `0.1072` | `0.23` | `0.4682` | `0.15` | `0.7746` | `0.6952` | `[[23933, 5221], [2058, 3204]]` |
| `C` | `0.4179` | `0.8125` | `0.1068` | `0.23` | `0.4706` | `0.15` | `0.7780` | `0.6969` | `[[23954, 5200], [2043, 3219]]` |

Removing exact `(X, y)` duplicates shifts baseline positive prevalence from `13.97%` to `15.29%` while maintaining identical relative ordering (`C > B > A`: `0.4179 > 0.4136 > 0.2769`).

---

## 11. Limitations & Reproducibility Details

- **No Final Model-Family Conclusion Yet:** Random Forest and XGBoost remain to be evaluated in subsequent Phase 3 steps; paired bootstrap / McNemar significance testing will run once all three model families are completed on the locked primary test split.
- **Linear Additive Assumptions:** Logistic Regression assumes additive log-odds effects across one-hot ordinal brackets and standardized numerical counts; non-linear interactions (`BMI x Age`, `HighBP x HighChol`) are deferred to tree-based models.
- **Artifact Outputs (`artifacts/phase3/logistic_regression/`, ignored by Git):**
  - Per-experiment `validation_configs.json`, `run_summary.json`, `test_predictions.csv` (aligned by `row_id` / `dedup_row_id`+`source_row_id`), and `model.joblib`.
  - Summaries: `summary/primary_summary.csv`, `summary/sensitivity_summary.csv`, `summary/dedup_summary.csv`, `summary/all_validation_configs.csv`, `summary/run_manifest.json`.
- **Reproduce Commands:**
  ```powershell
  python -m src.models.logistic_regression
  pytest -v
  ```
