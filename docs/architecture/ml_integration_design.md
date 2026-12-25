# DiaPrevent — ML Integration & Inference Architecture

**Document:** `docs/architecture/ml_integration_design.md`  
**Status:** Phase 4 — Product Architecture & Technical Design (Pre-Implementation, Review-Corrected)  
**Authoritative Research Foundation:** [phase3_modeling_protocol.md](../../reports/phase3_modeling_protocol.md), [phase3_xgboost_report.md](../../reports/phase3_xgboost_report.md), [phase3_calibration_report.md](../../reports/phase3_calibration_report.md), [phase3_explainability_report.md](../../reports/phase3_explainability_report.md), [phase3_final_experimental_report.md](../../reports/phase3_final_experimental_report.md), [feature_groups.py](../../src/data/feature_groups.py), [preprocessing.py](../../src/data/preprocessing.py), [validation.py](../../src/data/validation.py)

---

## 1. Verified Primary Model & Phase 3 Artifacts

All runtime ML specifications trace strictly to frozen Phase 3 artifacts without retraining or post-test modification, and runtime invocation is gated strictly to consented `18+` adults who affirm no known diabetes and no known prediabetes diagnosis (`diabetes_care_status == 'none'`, excluding `< 18`, `'unsure'`, `'prediabetes'`, and `'diagnosed_*'` profiles; this restriction does not establish clinical validity):

- **Primary Model (`XGBoost Primary C`):**
  - **Artifact Directory:** `artifacts/phase3/xgboost/primary/C/` containing `model.joblib`, `run_summary.json`, `validation_configs.json`, and `test_predictions.csv`.
  - **Verified SHA-256 Checksums:**
    - `model.joblib`: `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`
    - `run_summary.json`: `ABE4ABDA2EBCBC2F0C9554836BAE95AE50FB077A49A223E19F88DB2D62229565`
  - **Selected Configuration:** `xgb_d5_lr0.05_unweighted` — `Pipeline([("preprocessor", build_tree_preprocessor(features)), ("model", XGBClassifier(n_estimators=300, max_depth=5, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, scale_pos_weight=1.0, eval_metric="aucpr", tree_method="hist", random_state=42, n_jobs=-1))])`.
  - **Verified Validation Performance (`n_val = 37,911`, `5,293` positives / `13.9616%`):**
    - `PR-AUC = 0.4381` (`0.438082`), `ROC-AUC = 0.8328` (`0.832801`), `Brier = 0.0962` (`0.096249`).
  - **Verified Locked Test Performance (`n_test = 37,867`, `5,291` positives / `13.9726%`):**
    - `PR-AUC = 0.4383 [0.4263, 0.4503]` (`0.438346`), `ROC-AUC = 0.8311 [0.8257, 0.8364]` (`0.831084`), `Brier = 0.0966` (`0.096558`), `BSS = +0.1967`, `LogLoss = 0.3114` (`0.311383`), logistic calibration slope `0.9973`, intercept-at-slope-1 `+0.0061`, uniform `ECE (10) = 0.0052` (`0.005237`), quantile `ECE (10) = 0.0041` (`0.004121`).
- **Secondary Research-Comparison Candidates (Optional Config Flag Only, Not Default UI):**
  - `random_forest_primary_c` (`rf_d16_leaf20_unweighted`, `test PR-AUC = 0.4359`, `p_holm = 0.3520` vs. XGBoost, `test Brier = 0.0970`, calibration slope `1.1297`, $\tau^*_{\text{screen}} = 0.17$, $\tau^*_{\text{F1}} = 0.23$).
  - `logistic_regression_primary_c` (`lr_c0.1_unweighted`, `test PR-AUC = 0.4159`, `test Brier = 0.0983`, $\tau^*_{\text{screen}} = 0.15$, $\tau^*_{\text{F1}} = 0.21$).
  - `xgboost_primary_c_s1` (`xgb_d3_lr0.1_unweighted`, `18` features excluding `CholCheck`, `AnyHealthcare`, `NoDocbcCost`; `test PR-AUC = 0.4351`, `test Brier = 0.0968`, $\tau^*_{\text{screen}} = 0.16$, $\tau^*_{\text{F1}} = 0.23$).
  - **Explicit Exclusion:** Cost-weighted models such as `Primary C-S2 XGBoost` (`xgb_d3_lr0.1_balanced`, `scale_pos_weight = 6.1845`, mean predicted probability `0.3921`, `test Brier = 0.1827`, `BSS = -0.5197`) shift probability calibration and **must never** be served as uncalibrated outputs.

---

## 2. Exact `21`-Feature Schema & Preprocessing Contract

Verified against `artifacts/phase3/xgboost/primary/C/run_summary.json`, `src/data/feature_groups.py` (`ALL_FEATURES`), and `src/data/validation.py` (`DOMAIN_BOUNDS`):

| Order | Column Name | Domain | `build_tree_preprocessor` Behavior | Valid API Bounds | Intake Description |
|---:|---|---|---|---|---|
| 1 | `Smoker` | `L` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Smoked $\ge 100$ cigarettes in life |
| 2 | `PhysActivity` | `L` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Leisure physical activity in past 30 days |
| 3 | `Fruits` | `L` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Consume fruit $\ge 1$ time/day |
| 4 | `Veggies` | `L` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Consume vegetables $\ge 1$ time/day |
| 5 | `HvyAlcoholConsump` | `L` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Men $>14$ / women $>7$ drinks/week |
| 6 | `HighBP` | `H` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Ever told blood pressure is high |
| 7 | `HighChol` | `H` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Ever told cholesterol is high |
| 8 | `CholCheck` | `H` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Cholesterol check in past 5 years |
| 9 | `Stroke` | `H` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Ever told you had a stroke |
| 10 | `HeartDiseaseorAttack` | `H` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | CHD or myocardial infarction history |
| 11 | `GenHlth` | `H` | Ordinal `1..5` (`most_frequent`, native int) | `int` $\in [1, 5]$ | `1` Excellent to `5` Poor |
| 12 | `MentHlth` | `H` | Numerical (`median`, unscaled) | `int` $\in [0, 30]$ | Poor mental health days (past 30 days) |
| 13 | `PhysHlth` | `H` | Numerical (`median`, unscaled) | `int` $\in [0, 30]$ | Poor physical health days (past 30 days) |
| 14 | `DiffWalk` | `H` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Serious difficulty walking/climbing stairs |
| 15 | `AnyHealthcare` | `H` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Any health insurance coverage |
| 16 | `NoDocbcCost` | `H` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | Could not see doctor due to cost (past 12m) |
| 17 | `BMI` | `H` | Numerical (`median`, unscaled) | `int` $\in [10, 100]$ (computed from height/weight rounded to nearest `int`, checked within `[10, 100]`) | Anthropometric body mass index |
| 18 | `Age` | `D` | Ordinal `1..13` (`most_frequent`, native int) | `int` $\in [1, 13]$ | `1` (18–24) to `13` (80+); `< 18` blocked |
| 19 | `Sex` | `D` | Binary (`most_frequent`) | `int` $\in \{0, 1\}$ | `0` Female, `1` Male |
| 20 | `Education` | `D` | Ordinal `1..6` (`most_frequent`, native int) | `int` $\in [1, 6]$ | `1` Never/K to `6` College 4+ yrs |
| 21 | `Income` | `D` | Ordinal `1..8` (`most_frequent`, native int) | `int` $\in [1, 8]$ | `1` `< $10k` to `8` `>= $75k` |

- **Inference Contract & Column Ordering Detail:**
  - `MLInferenceService` constructs a single-row `pandas.DataFrame` ordered as `list(pipeline.named_steps["preprocessor"].feature_names_in_)` (which equals the `21`-feature list above) and executes `pipeline.predict_proba(X_df)[:, 1]`.
  - Internally, `build_tree_preprocessor` (`ColumnTransformer` from `src/data/preprocessing.py`) emits columns stacked as `binary_cols + ordinal_cols + numerical_cols` (`prep.get_feature_names_out()`), preserving integer ordinal codes `1..K` and unscaled numericals (`MentHlth`, `PhysHlth`, `BMI`).
  - Although `SimpleImputer` safeguards exist inside the fitted pipeline, API validation (`422`) requires all `21` predictors so assessments are never silently distorted by population medians.

---

## 3. Model Bundle Strategy & Fresh-Clone Fail-Closed Policy (`U2`)

1. **No Raw Dataset Dependency & No Git-Committed Binaries:** Large `.joblib` artifacts (`artifacts/`) and raw CSVs (`data/`) stay `.gitignore`d and are never committed to Git. Web runtime never touches `data/raw/` or `data/processed/`.
2. **Self-Contained `MODEL_BUNDLE_DIR`:** Bootstrapped via `scripts/bootstrap_model_bundle.py` (downloading an approved bundle release or validating locally regenerated Phase 1–3 artifacts) containing:
   - `model.joblib` (`XGBoost Primary C`, verified against `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`)
   - `run_summary.json` (verified against `ABE4ABDA2EBCBC2F0C9554836BAE95AE50FB077A49A223E19F88DB2D62229565`)
   - `shap_background_100.npz` (anonymized `100`-row `Xt` matrix transformed from the deterministic `seed = 42` stratified `primary/train.csv` background sample whose `row_id` list matches `explainability_manifest.json` `b56ab3af1265c411e87b162a1e7f6508f35e7d6b07be0269bdbd53f4bb1e1b19`)
   - `bundle_manifest.json` (SHA-256 digests + library version check for `xgboost==3.2.0`, `scikit-learn==1.9.1`, `shap==0.51.0`, `joblib==1.6.0`, `numpy==2.4.6`, `pandas==3.1.2`).
3. **Fail-Closed Startup:** If any bundle file is absent or fails SHA-256 verification on a fresh clone, `/health/ready` and `POST /assessments` fail closed with `503 MODEL_ARTIFACT_UNAVAILABLE` rather than training at startup or returning placeholder predictions.

---

## 4. Frozen Research Operating Points & Qualified Output Presentation (`U3`)

- **Frozen XGBoost `Primary C` Research Operating Points (from `run_summary.json` — NOT Clinical Thresholds):**
  - **$\tau^*_{\text{screen}} = 0.16$** (validation recall $\ge 0.75$ operating point):
    - Validation (`n = 37,911`): `Recall = 0.7674`, `Specificity = 0.7441`, `Precision = 0.3273`, `F1 = 0.4589`.
    - Locked Test (`n = 37,867`): `Recall = 0.7501` (`TP = 3,969`, `FN = 1,322`), `Specificity = 0.7463` (`TN = 24,310`, `FP = 8,266`), `Precision/PPV = 0.3244`, `F1 = 0.4529`, `Balanced Accuracy = 0.7482`.
  - **$\tau^*_{\text{F1}} = 0.23$** (validation F1-maximizing operating point):
    - Validation: `Recall = 0.6301`, `Specificity = 0.8356`, `Precision = 0.3835`, `F1 = 0.4768`.
    - Locked Test: `Recall = 0.6169` (`TP = 3,264`, `FN = 2,027`), `Specificity = 0.8365` (`TN = 27,249`, `FP = 5,327`), `Precision/PPV = 0.3799`, `F1 = 0.4702`, `Balanced Accuracy = 0.7267`.
- **Qualified Experimental Result & Transparent Numerical Output (`U3`):**
  - Store exact raw `predicted_probability` internally in `assessment_results` and expose it strictly on assessment create/detail payloads (`POST /api/v1/assessments`, `GET /api/v1/assessments/{assessment_id}`) as **`research_model_output`** (`float` on the `0–1` dataset classification scale, preserving exact original precision)—**never present it to users as a percentage chance of developing diabetes, clinical risk score, diagnosis, future-onset forecast, or unvalidated `"survey similarity"` measurement, and never expose it on unrelated endpoints (Dashboard summary, Privacy export, or AI Coach prompts)**.
  - Pair `research_model_output` with the three qualified categorical tiers tied explicitly to the frozen research operating points and the mandatory framing: *"This is the model's estimated probability of the combined self-reported diabetes/prediabetes classification label in its research dataset. It is not a clinical diagnosis, a validated personal risk estimate, or a prediction of future diabetes."*
    1. **`below_research_operating_points`** (`p < 0.16`): *"Below Research Screening Operating Point — not a rule-out."* Mandatory non-reassurance warning notes that `1,322` of `5,291` positive test observations (`25.0%`) in Phase 3 fell below $\tau^*_{\text{screen}} = 0.16$, so clinical screening tests remain necessary whenever indicated.
    2. **`research_screening_band`** (`0.16 <= p < 0.23`): *"Meets Research Screening Operating Point ($\tau^*_{\text{screen}} = 0.16$)."*
    3. **`research_balanced_band`** (`p >= 0.23`): *"Meets Research Screening & Balanced Operating Points ($\tau^*_{\text{screen}} = 0.16, \tau^*_{\text{F1}} = 0.23$)."*
  - Every result displays: (a) combined positive class definition (`prediabetes or diabetes`, `13.93%` survey prevalence), (b) cross-sectional limitation and lack of clinical validation, and (c) explicit test operating-point context (`PPV ≈ 32.4%` at $\tau^*_{\text{screen}}$, meaning ~2 of 3 flagged research records did not report diabetes/prediabetes).

---

## 5. Single-Row Interventional SHAP Integration

- **Explainer & Output Scale (Matching `src/evaluation/explainability.py`):**
  - Transform the validated input row with `Xt = prep.transform(X_df[expected_in])` (converting to `float64` array in `prep.get_feature_names_out()` order).
  - Run cached `shap.TreeExplainer(model, data=Xt_bg_100, feature_perturbation="interventional", model_output="raw")`, operating on the **log-odds (`margin`)** scale (`expected_value ≈ -2.6948` per `explainability_manifest.json`).
  - Map transformed indices back to parent feature names via `prep.get_feature_names_out()` (preserving exact mapping between `ColumnTransformer` output order and the `21` original features).
  - Verify exact single-row additivity (`|base_value + sum(shap_values) - model.predict(Xt, output_margin=True)[0]| < 1e-4`; observed Phase 3 max error `5.48e-6`).
- **Assumptions & Caveats:**
  - Interventional perturbations break feature correlations (e.g., `GenHlth` vs. `PhysHlth`/`DiffWalk`, `Education` vs. `Income`) and reflect statistical model weights on BRFSS survey data—not causal effects (illustrated by `HvyAlcoholConsump` exhibiting a negative feature-vs-SHAP correlation of `-0.3880` in Phase 3).
  - If SHAP execution raises an unexpected error, `MLInferenceService` logs the redacted fault, saves the categorical assessment with `shap_contributions_json = null`, and omits factor drivers cleanly rather than failing the request or returning fabricated attributions.
