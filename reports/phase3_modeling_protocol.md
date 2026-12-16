# DiaPrevent — Phase 3 Modeling Research Protocol

**Project:** DiaPrevent — AI-Assisted Diabetes Risk Assessment and Preventive Health Platform
**Protocol File:** `reports/phase3_modeling_protocol.md`
**Baseline Commit:** `0e449ce` (`main`)
**Upstream Dependencies:** `reports/phase2_research_protocol.md`, `reports/phase2_preprocessing_report.md`
**Dataset:** CDC Diabetes Health Indicators (UCI ID `891`; `253,680` rows x `22` columns; raw SHA-256 `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`)
**Status:** Methodology specification only — **no models have been trained in this step**

---

## 1. Research Objectives

### Primary Research Question

> *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"*

### Secondary Methodological Objectives

1. Quantify incremental predictive performance beyond shared demographics (`A` vs. `D0`, `B` vs. `D0`, `C` vs. `A`, `C` vs. `B`) on identical held-out test records.
2. Assess robustness against potentially downstream healthcare-utilization/symptom indicators (`B-S1`, `C-S1`, `B-S2`, `C-S2`).
3. Stress-test reduced-feature generalization to unseen feature combinations via approved per-experiment sensitivity splits (`A`, `B`, `B-S1`, `C-S1`, `B-S2`, `C-S2`).
4. Verify stability of experiment rankings on the exact `(X, y)` deduplicated dataset (`229,474` rows).

---

## 2. Experiment Matrix (Locked to Phase 2 Definitions)

All feature definitions and split assignments are imported strictly from `src/data/feature_groups.py` and `src/data/prepare_datasets.py` (`load_experiment_splits`). No feature membership or split definitions are altered.

### Domain Feature Blocks (`21` Predictors Total)

- **`L` (Lifestyle, `5` features):** `Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`
- **`H` (Health Indicators, `12` features):** `HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, `BMI`
- **`D` (Demographics, `4` features):** `Age`, `Sex`, `Education`, `Income`
- **`H-S1` (`9` features):** `H` minus `{CholCheck, AnyHealthcare, NoDocbcCost}`
- **`H-S2` (`6` features):** `H` minus `{CholCheck, AnyHealthcare, NoDocbcCost, GenHlth, DiffWalk, PhysHlth}`

### Approved Experiments & Split Assignments

| Experiment ID | Formula | # Feats | Primary Split (`C`-Grouped) | Sensitivity Split (Own-Signature) | Deduplicated (`dedup_c`) Track | Role in Study |
|---|---|---:|---|---|---|---|
| **`D0`** | `D` | `4` | Yes (`177,902 / 37,911 / 37,867`) | **No** (coarse `1,128`-cell grid) | Optional reference | Demographic baseline |
| **`A0`** | `L` | `5` | Yes (`177,902 / 37,911 / 37,867`) | **No** (coarse `32`-cell grid) | Optional reference | Unadjusted lifestyle reference |
| **`B0`** | `H` | `12` | Yes (`177,902 / 37,911 / 37,867`) | **No** (reference baseline) | Optional reference | Unadjusted health-indicator reference |
| **`A`** | `L + D` | `9` | Yes (`177,902 / 37,911 / 37,867`) | **Yes** (`173,111 / 41,259 / 39,310`) | Yes (`160,642 / 34,416 / 34,416`) | Primary lifestyle track |
| **`B`** | `H + D` | `16` | Yes (`177,902 / 37,911 / 37,867`) | **Yes** (`177,917 / 37,810 / 37,953`) | Yes (`160,642 / 34,416 / 34,416`) | Primary health-indicator track |
| **`C`** | `L + H + D` | `21` | Yes (`177,902 / 37,911 / 37,867`) | **No** (`C` is the primary split) | Yes (`160,642 / 34,416 / 34,416`) | Primary combined track |
| **`B-S1`** | `H-S1 + D` | `13` | Yes (`177,902 / 37,911 / 37,867`) | **Yes** (`178,092 / 37,840 / 37,748`) | — | Care-utilization exclusion sensitivity |
| **`C-S1`** | `L + H-S1 + D` | `18` | Yes (`177,902 / 37,911 / 37,867`) | **Yes** (`177,855 / 37,926 / 37,899`) | — | Care-utilization exclusion sensitivity |
| **`B-S2`** | `H-S2 + D` | `10` | Yes (`177,902 / 37,911 / 37,867`) | **Yes** (`177,724 / 38,461 / 37,495`) | — | Strict downstream exclusion sensitivity |
| **`C-S2`** | `L + H-S2 + D` | `15` | Yes (`177,902 / 37,911 / 37,867`) | **Yes** (`177,359 / 38,325 / 37,996`) | — | Strict downstream exclusion sensitivity |

- **Target Variable:** `Diabetes_binary` (`0` = No diabetes, `86.07%`; `1` = Prediabetes or diabetes, `13.93%` primary / `15.29%` deduplicated).
- **Split Integrity:** All `10` primary runs share the exact same `train`, `val`, and `test` records (`0` cross-partition 21-feature overlap). Each of the `6` sensitivity splits (`A`, `B`, `B-S1`, `C-S1`, `B-S2`, `C-S2`) enforces `0` cross-partition overlap on its own feature signature.

---

## 3. Planned Model Families

Only the following three model families will be evaluated:

1. **Logistic Regression (`sklearn.linear_model.LogisticRegression`) — Interpretable Linear Baseline**
   - *Purpose:* Establishes a transparent, additive log-odds baseline with directly inspectable coefficients and strong probability-calibration behavior.
   - *Scientific Role:* Tests whether simple linear combinations of indicators capture most of the signal in `L+D`, `H+D`, and `L+H+D`, providing a rigorous benchmark against which non-linear models must justify added complexity.
2. **Random Forest (`sklearn.ensemble.RandomForestClassifier`) — Non-Linear Bagged Tree Ensemble**
   - *Purpose:* Captures threshold effects, non-linearities (e.g., `BMI` and `Age` risk curves), and higher-order feature interactions via variance-reducing bootstrap aggregation.
   - *Scientific Role:* Requires no feature scaling, handles mixed binary/ordinal/zero-inflated inputs naturally, and separates interaction gains from gradient-boosting optimization.
3. **XGBoost (`xgboost.XGBClassifier`) — Gradient-Boosted Decision Trees**
   - *Purpose:* Builds additive regularized trees sequentially to minimize log-loss and capture subtle residual interactions across imbalanced tabular survey features.
   - *Scientific Role:* Represents a strong modern tabular ML architecture with native imbalance weighting (`scale_pos_weight`) and explicit regularization (`max_depth`, `min_child_weight`, `reg_lambda`, `subsample`).

*Environment Note:* `scikit-learn 1.9.1` is already installed in `.venv`. `xgboost` is not yet installed in `.venv` (to avoid unnecessary dependencies during protocol definition) and will be added cleanly to `requirements.txt` and verified in `.venv` at the start of Phase 3, Step 2.

---

## 4. Preprocessing Rules & Leakage Prevention

All preprocessing uses the existing Phase 2 factories in `src/data/preprocessing.py` wrapped inside `sklearn.pipeline.Pipeline([('preprocessor', ...), ('model', ...)])`:

- **Linear Model Preprocessing (`build_linear_preprocessor`):**
  - **Binary (`14` cols):** `SimpleImputer(strategy="most_frequent")` -> numeric `{0, 1}` passthrough.
  - **Ordinal (`GenHlth`, `Age`, `Education`, `Income`):** `SimpleImputer(strategy="most_frequent")` -> `OneHotEncoder(categories=ORDINAL_CATEGORIES, handle_unknown="ignore", sparse_output=False)` (`drop=None` with L2 regularization preserves symmetric category regularization and safe handling of unseen categories).
  - **Numerical (`BMI`, `MentHlth`, `PhysHlth`):** `SimpleImputer(strategy="median")` -> `StandardScaler` (primary; `RobustScaler` and `add_health_day_indicators=True` evaluated as training-only pipeline options).
- **Tree Model Preprocessing (`build_tree_preprocessor` — Random Forest & XGBoost):**
  - **Binary & Ordinal:** `SimpleImputer(strategy="most_frequent")` -> native `{0, 1}` and integer ordinal codes `1..K` (no one-hot explosion).
  - **Numerical:** `SimpleImputer(strategy="median")` -> raw `BMI`, `MentHlth`, and `PhysHlth` values preserved without scaling.
- **Strict Leakage Rules:**
  - `load_experiment_splits` strips all tracking identifiers (`row_id`, `source_row_id`, `dedup_row_id`, `group_id`, `ID`) before any pipeline receives `X`.
  - Preprocessors are returned **unfitted** and fitted **exclusively on `X_train`** (or inside training folds). Validation and test partitions are transformed only via `.transform()` / `pipeline.predict_proba()`.
  - No changes to `src/data/preprocessing.py` are needed (code inspection confirmed zero defects).

---

## 5. Class-Imbalance Handling Strategy

Because `Diabetes_binary` has `86.07%` class `0` and `13.93%` class `1` (`~6.18:1` ratio; `~5.54:1` in `dedup_c`), Phase 3 will compare unweighted vs. cost-sensitive training configurations on validation data:

- **Logistic Regression:** Compare `class_weight=None` vs. `class_weight="balanced"`.
- **Random Forest:** Compare `class_weight=None` vs. `class_weight="balanced_subsample"` (and `"balanced"`).
- **XGBoost:** Compare `scale_pos_weight=1.0` vs. `scale_pos_weight = n_neg_train / n_pos_train` (computed strictly from `y_train` only, e.g., `~6.18` on `primary_c`).
- **No Automatic SMOTE or Resampling:** SMOTE and synthetic oversampling are **not** used by default because synthetic interpolation across discrete binary/ordinal survey codes can create unrealistic survey profiles and distort probability calibration. If resampling is ever explored later, it must occur strictly inside training folds within an imbalanced-learn pipeline—never before splitting and never on `val` or `test`.
- **Calibration Awareness:** Because `class_weight="balanced"` and `scale_pos_weight > 1` shift predicted probabilities upward (degrading Brier score), validation metrics will track **both** ranking (PR-AUC / ROC-AUC) and calibration (Brier score), and model selection will never rely on `test` performance.

---

## 6. Evaluation Metrics

### Why Accuracy Alone Is Inadequate

A trivial classifier predicting `0` for every observation achieves **`86.07%` accuracy** on `primary_c` while achieving **`0.00` recall** on all `35,346` prediabetes/diabetes cases. Therefore, accuracy must never be used as a standalone comparison metric.

### Metric Taxonomy

1. **Ranking Metrics (Threshold-Independent):**
   - **PR-AUC (Average Precision) — Primary Evaluation Metric:** Emphasizes positive-class precision across recall levels under class imbalance (random-guessing baseline equals prevalence `0.1393` on `primary_c`, `0.1529` on `dedup_c`).
   - **ROC-AUC:** Measures threshold-free ranking discrimination across true-positive and false-positive rates.
2. **Probability-Calibration Metric:**
   - **Brier Score:** Mean squared error of predicted probabilities ($\frac{1}{N}\sum (\hat{p}_i - y_i)^2$), measuring probabilistic accuracy essential for risk-scoring interpretation.
3. **Threshold-Dependent Classification Metrics (Evaluated at Validation-Selected Thresholds):**
   - **Precision (Positive Predictive Value)**
   - **Recall (Sensitivity / True Positive Rate)**
   - **Specificity (True Negative Rate)**
   - **F1-Score**
   - **Balanced Accuracy** (`(Sensitivity + Specificity) / 2`)
   - **Confusion Matrix** (`TN`, `FP`, `FN`, `TP`)

---

## 7. Threshold-Selection Methodology (Validation-Only)

Default `0.50` cutoffs under-predict the `13.93%` minority class for unweighted models and distort operating points under weighted models. Thresholds will be selected **exclusively on `val` predicted probabilities** ($\hat{p}_{\text{val}}$):

1. Sweep candidate thresholds across the deterministic grid $\tau \in \{0.01, 0.02, \dots, 0.99\}$ on $\hat{p}_{\text{val}}$ against $y_{\text{val}}$.
2. Record two complementary validation-selected operating thresholds per model-experiment pair with **deterministic tie-breaking**:
   - **$\tau^*_{\text{F1}}$ (Primary Balanced Operating Point):** Maximizes validation **F1-score**. Equal-objective ties are resolved deterministically in strict order:
     1. Higher validation `F1` (up to `1e-12` floating-point tolerance, or exact discrete confusion-matrix F1).
     2. Higher validation `Recall` (prioritizing case detection when F1 ties).
     3. Largest threshold $\tau$ (strictest cutoff / highest precision if both F1 and Recall tie).
   - **$\tau^*_{\text{screen}}$ (High-Sensitivity Screening Operating Point):** Maximizes validation **Specificity** over the feasible set $\{\tau : \text{Recall}(\tau) \ge 0.75\}$. Ties are resolved deterministically in strict order:
     1. Higher validation `Specificity` within the feasible set `Recall >= 0.75`.
     2. Higher validation `Recall` if Specificity ties.
     3. Largest threshold $\tau$ if both Specificity and Recall tie.
     4. *Infeasible fallback:* If no grid threshold satisfies `Recall >= 0.75`, select the threshold maximizing `(Recall, Specificity, tau)` in that order and log `feasible_recall_target = false`.
3. Log $\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$, feasibility flags, and all corresponding `val` metrics before touching `test`.
4. Freeze the fitted pipeline and thresholds ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$), then evaluate **once** on `test`. **Test labels are never used to select or adjust thresholds.**

---

## 8. Hyperparameter Tuning, Model Selection & Test-Set Protection

To balance scientific rigor with reasonable runtime on `253,680` rows for a 2-credit university project, the evaluation workflow enforces a strict four-stage separation:

### Four-Stage Separation of Decisions

1. **Validation-Based Hyperparameter Tuning (`train` -> `val`):** Fit all pre-specified hyperparameter configurations on `train` and select the hyperparameter set per `(experiment, model_family)` exclusively using **`val` PR-AUC**.
2. **Validation-Based Threshold Selection (`val` only):** Using the tuned model's $\hat{p}_{\text{val}}$, lock $\tau^*_{\text{F1}}$ and $\tau^*_{\text{screen}}$ via Section 7.
3. **Final Model Selection (`val` only, pre-test):** Any choice of a "winning" model family, imbalance-weighting setting, or primary preprocessing option for downstream reporting is finalized strictly from **`val` metrics** before evaluating `test`.
4. **Final Test-Set Evaluation (Single-Pass Comparative Reporting):** All pre-specified experiment-model configurations (`D0`, `A0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2` across the `3` model families, plus approved sensitivity tracks) are evaluated **once** on the locked `test` set solely to report unbiased comparative generalization results.

### Comparative Reporting vs. Test-Based Selection

- **Comparative test reporting** evaluates a *pre-specified, frozen* set of experiments and model families on `test` to answer the research question (`A` vs. `B` vs. `C`) and document sensitivity robustness.
- **Test-based selection** (choosing hyperparameters, decision thresholds, class weights, feature subsets, or deciding a winner based on `test` scores and then modifying or pruning configurations afterward) is **strictly prohibited**.
- Once `test` metrics are computed, **no subsequent model modifications, re-tuning, threshold adjustments, or selection decisions may be based on `test` results**.

### Pre-Specified Bounded Grids (`random_state = 42`)

- **Logistic Regression (`8` configs):** `C` in `[0.01, 0.1, 1.0, 10.0]`, `class_weight` in `[None, "balanced"]`, `solver="lbfgs"`, `max_iter=1000` (with optional `add_health_day_indicators` comparison selected strictly on `val` for `B`/`C`).
- **Random Forest (`8` configs):** `n_estimators=200`, `max_depth` in `[10, 16]`, `min_samples_leaf` in `[5, 20]`, `class_weight` in `[None, "balanced_subsample"]`, `max_features="sqrt"`.
- **XGBoost (`8` configs):** `n_estimators=300` (or early stopping monitored on `val` AUCPR), `max_depth` in `[3, 5]`, `learning_rate` in `[0.05, 0.1]`, `subsample=0.8`, `colsample_bytree=0.8`, `scale_pos_weight` in `[1.0, pos_weight_train]`, `eval_metric="aucpr"`.
- *(Optional internal cross-validation inside `train` via `StratifiedGroupKFold` grouped by 21-feature `group_id` may be used for stability diagnostics on `C`, never touching `val` thresholds or `test`.)*

---

## 9. Reproducibility & Statistical Reporting Plan

### Required Per-Run Logged Fields

Every executed run must write a structured artifact (JSON/CSV) containing:
- `experiment_id`, `split_mode` (`primary`, `sensitivity`, `dedup`), `model_family`, `random_seed` (`42`)
- `train_size`, `val_size`, `test_size` and exact class `0`/`1` distributions
- `preprocessing_config` and exact model `hyperparameters`
- `selected_thresholds` (`tau_f1`, `tau_screen`) selected on `val`
- Full `val_metrics` and locked `test_metrics` (PR-AUC, ROC-AUC, Brier score, Precision, Recall, Specificity, F1, Balanced Accuracy)
- `confusion_matrix` (`[[TN, FP], [FN, TP]]`) at each operating threshold
- `execution_time_sec` (fit + inference runtime)

### Confirmatory vs. Sensitivity Inference & Test-Set Identity Rules

Paired statistical tests (paired bootstrap and McNemar's test) are **valid ONLY when both compared models evaluate on 100% identical test `row_id`s**. Direct manifest verification (`primary_split_manifest.csv`, `sensitivity_splits.csv`, `dedup_split_manifest.csv`) establishes exact test-set identity:

- **Identical Test Observations (`mode="primary"`, `n = 37,867`):** All `10` experiments (`D0`, `A0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2`) evaluated on `primary_c` share the exact same `37,867` test `row_id`s (`32,576` class `0`, `5,291` class `1`; `100%` overlap).
- **Non-Identical Test Observations (`mode="sensitivity"` and `mode="dedup"`):** Every own-signature sensitivity split has a different test `row_id` set (`sens_A`: `39,310`; `sens_B`: `37,953`; `sens_B_S1`: `37,748`; `sens_C_S1`: `37,899`; `sens_B_S2`: `37,495`; `sens_C_S2`: `37,996`), sharing only `14.55%–15.50%` of test rows with `primary_c` or each other (`sens_C_S1 ∩ sens_B_S1 = 5,514` [`14.55%`]; `sens_C_S2 ∩ sens_B_S2 = 5,546` [`14.60%`]; `primary_c ∩ sens_C_S1 = 5,748` [`15.18%`]; `primary_c ∩ sens_C_S2 = 5,681` [`15.00%`]; `sens_B ∩ sens_B_S1 = 5,564` [`14.66%`]; `sens_B ∩ sens_B_S2 = 5,549` [`14.62%`]). Likewise, `dedup_c` (`34,416` test rows) shares only `5,200` rows (`13.73%`) with `primary_c`.

#### 1. Primary Confirmatory Inference (`mode="primary"`, `n = 37,867`, Identical Test Set)
- **Combined Primary Confirmatory Family ($m_{\text{primary}} = m_1 + m_2 = 24$ paired contrasts):**
  - **Family 1 — Primary Feature-Group Comparisons ($m_1 = 15$ contrasts):** `C vs. B`, `C vs. A`, `B vs. A`, `A vs. D0`, and `B vs. D0` across `LogisticRegression`, `RandomForest`, and `XGBoost` (`5 x 3 = 15`).
  - **Family 2 — Primary Model-Family Comparisons ($m_2 = 9$ contrasts):** `RandomForest vs. LogisticRegression`, `XGBoost vs. LogisticRegression`, and `XGBoost vs. RandomForest` on `A`, `B`, and `C` (`3 x 3 = 9`).
- **Primary Confirmatory Endpoint ($\Delta\text{PR-AUC}$):** Stratified paired bootstrap resampling (`B = 1,000`, `seed = 42`), drawing **identical sampled test-row indices** across compared models (`32,576` class `0` and `5,291` class `1` draws with replacement per replicate). Report 95% percentile bootstrap CIs for $\Delta\text{PR-AUC}$ and two-sided paired bootstrap p-values (`2 * min(P(Delta <= 0), P(Delta >= 0))`, floored at `1 / (B + 1)`), adjusted with **Holm–Bonferroni across all $m_{\text{primary}} = 24$ primary contrasts**.
- **Secondary Ranking Endpoint ($\Delta\text{ROC-AUC}$):** Computed on the exact same `B = 1,000` paired bootstrap replicates, treated as a **separate $m = 24$ secondary multiplicity family** (Holm–Bonferroni adjusted within ROC-AUC, secondary to PR-AUC).
- **Thresholded Binary Agreement (McNemar's Test):** Restricted strictly to predictions on the identical `37,867` primary test observations at each model's **independently validation-selected threshold** (exact binomial when $n_{01} + n_{10} < 25$, continuity-corrected $\chi^2$ otherwise). Testing $\tau^*_{\text{F1}}$ ($m = 24$) and $\tau^*_{\text{screen}}$ ($m = 24$) yields `48` total primary McNemar tests; report raw p-values, within-threshold Holm-adjusted p-values ($m = 24$), and combined-threshold Holm-adjusted p-values ($m = 48$).

#### 2. Secondary Paired Sensitivity Analysis (`mode="primary"` ONLY, `n = 37,867`)
- **Family 3 — Primary-Split Leakage-Sensitivity Contrasts ($m_3 = 18$ paired contrasts):** `C-S1 vs. B-S1`, `C-S2 vs. B-S2`, `C vs. C-S1`, `C vs. C-S2`, `B vs. B-S1`, and `B vs. B-S2` across `LR`, `RF`, and `XGB` (`6 x 3 = 18`) evaluated **strictly under `mode="primary"`** (where all `6` pairs share the identical `37,867` test `row_id`s). Clearly labeled **secondary/exploratory paired sensitivity**, with Holm–Bonferroni applied within Family 3 (`m_3 = 18` per metric: PR-AUC, ROC-AUC, and McNemar $\tau^*_{\text{F1}}$ / $\tau^*_{\text{screen}}$).

#### 3. Descriptive-Only & Non-Paired Secondary Analyses
When two runs use **different test observations** (`mode="sensitivity"` own-signature splits, or cross-split comparisons against `primary_c` / `dedup_c`), **do NOT run paired bootstrap, do NOT run McNemar's test, do NOT describe contrasts as paired, and do NOT reuse `primary_c` bootstrap indices** (partial ~15% row overlap also violates independent-sample assumptions):
- **`A0` and `B0` (`mode="primary"`):** Reported **descriptively** as unadjusted baselines with point estimates and individual stratified bootstrap 95% CIs (`B = 1,000` on `primary_c` test rows), outside confirmatory hypothesis testing.
- **Own-Signature Sensitivity Experiments (`mode="sensitivity"`: `sens_A`, `sens_B`, `sens_B_S1`, `sens_C_S1`, `sens_B_S2`, `sens_C_S2`):** Reported **descriptively only**—each run reports its own `n_test`, point estimates (PR-AUC, ROC-AUC, Brier, thresholded metrics), and its own independent `B = 1,000` stratified bootstrap 95% CI on its own test set, verifying whether model/feature rankings remain consistent under zero reduced-signature overlap.
- **Deduplication Sensitivity (`mode="dedup"`, `dedup_c`, `n_test = 34,416`):** Cross-split comparisons against `primary_c` are **descriptive only**. All `dedup_c` models (`dedup A`, `dedup B`, `dedup C`) report point estimates and `dedup_c` stratified bootstrap 95% CIs (`29,154` class `0`, `5,262` class `1`). Because `dedup A`, `dedup B`, and `dedup C` share identical `34,416` `source_row_id` test rows within `dedup_c`, any optional within-`dedup_c` paired contrasts (`C vs. B`, `C vs. A`, `B vs. A` x `3` models = `9` contrasts) are explicitly labeled **exploratory within-`dedup_c` paired sensitivity** (`m_dedup = 9` Holm-adjusted within `dedup_c`) and kept strictly separate from the `24` primary confirmatory tests.

#### 4. Strict Confidence-Interval Interpretation Rule
- **Statistical significance must NOT be inferred from overlapping or non-overlapping individual confidence intervals alone.** Formal confirmatory inference relies strictly on the **paired difference bootstrap CI** ($\Delta$ excluding `0`) and **Holm-adjusted p-values** on identical test observations with the exact family size $m$ reported, always distinguishing statistical significance from practical/clinical effect size.

---

## 10. Scientific Limitations & Scope Boundaries

1. **Cross-Sectional Survey Data:** Predictors and `Diabetes_binary` were collected concurrently in BRFSS telephone interviews; results cannot establish temporal precedence.
2. **Combined Target Label:** `Diabetes_binary = 1` combines **prediabetes and diabetes** without distinguishing Type 1, Type 2, or gestational history.
3. **Adult-Only Population:** The dataset covers U.S. adults aged `18+` only and **does not apply to children or adolescents**.
4. **Status Classification, Not Future Onset:** Models estimate current diabetes-related status rather than predicting future diabetes incidence.
5. **Self-Reported Survey Bias:** Survey answers (e.g., `BMI`, smoking, diet, alcohol, hypertension) may contain recall or social-desirability bias, and undiagnosed individuals may be labeled `0`.
6. **No Causal Claims:** High feature importance or predictive lift between `L+D`, `H+D`, and `L+H+D` reflects statistical association, not causal mechanisms.
7. **Not Clinically Validated:** Model probability outputs are **academic research estimates, not clinical diagnoses**; DiaPrevent is not clinically validated for medical decision-making.
