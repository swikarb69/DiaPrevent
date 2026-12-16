# DiaPrevent — Phase 2 Research Protocol & Preprocessing Design

**Project:** DiaPrevent — AI-Assisted Diabetes Risk Assessment and Preventive Health Platform  
**Protocol File:** `reports/phase2_research_protocol.md`  
**Date:** 2026-12-16  
**Baseline Commit:** `5fb850b` (`main`)  
**Dataset Verified:** `data/raw/diabetes_health_indicators.csv` (`253,680` rows x `22` columns; SHA-256: `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`)

> **Distinction Between Verified Facts and Proposed Design:**  
> All counts, proportions, profile uniqueness numbers, and overlap checks in this document were directly measured from `data/raw/diabetes_health_indicators.csv`. All split rules, feature-group tracks, preprocessing pipelines, and evaluation thresholds represent the **proposed Phase 2 experimental protocol** prior to any model training or data transformation.

---

## 1. Research Objective

### Primary Research Question

> *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"*

### Scope & Scientific Framing

- **Task Type:** Cross-sectional binary classification of current self-reported diabetes/prediabetes status (`Diabetes_binary`).
- **Intended Interpretation:** Evaluating the incremental discriminative value of lifestyle indicators, health-status indicators, and their combination within an adult survey cohort.
- **Explicit Non-Claims:** This protocol does **not** model or validate future diabetes-onset prediction, laboratory-confirmed clinical diagnosis, causal risk-factor effects, or pediatric/adolescent risk assessment.

---

## 2. Dataset and Target Interpretation

- **Source:** UCI Machine Learning Repository, *CDC Diabetes Health Indicators* (Dataset ID `891`, DOI: `10.24432/C53919`), derived from CDC Behavioral Risk Factor Surveillance System (BRFSS) 2014 survey responses.
- **Dimensions:** `253,680` rows x `22` columns (`21` `int64` predictors + `1` `int64` target).
- **Population:** Non-institutionalized U.S. **adults** (`18+` years; lowest `Age` bracket is `1 = 18–24`).
- **Missing Values:** `0` missing values across all `22` columns.
- **Target Variable (`Diabetes_binary`):**
  - **`0` (No diabetes):** `218,334` rows (`86.07%` / `86.0667%`)
  - **`1` (Prediabetes or diabetes):** `35,346` rows (`13.93%` / `13.9333%`)
  - **Imbalance Ratio:** `6.18 : 1` (majority-to-minority)

Because `Diabetes_binary = 1` combines prediabetes and diabetes (and cannot separate Type 1, Type 2, or gestational history), positive predictions indicate **elevated likelihood of currently reporting prediabetes or diabetes** under survey conditions, not a clinical diagnosis.

---

## 3. Exact Feature-Group Definitions

All `21` predictor columns in `data/raw/diabetes_health_indicators.csv` are explicitly accounted for and partitioned into three non-overlapping domain blocks (`5 + 12 + 4 = 21` features):

| Domain Block | Count | Exact Column Names | Measurement Scale Breakdown |
|---|---|---|---|
| **Lifestyle & Behavioral (`L`)** | `5` | `Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump` | `5` binary (`0/1`) |
| **Health & Health-Status Indicators (`H`)** | `12` | `HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, `BMI` | `8` binary (`0/1`), `1` ordinal (`GenHlth`), `3` discrete numerical (`BMI`, `MentHlth`, `PhysHlth`) |
| **Demographic & Socioeconomic (`D`)** | `4` | `Age`, `Sex`, `Education`, `Income` | `1` binary (`Sex`), `3` ordinal (`Age`, `Education`, `Income`) |
| **Total Accounted Features** | **`21`** | All 21 features covered with `0` omissions and `0` overlaps | `14` binary, `4` ordinal, `3` numerical |

### Why `BMI` Is Assigned to Health Indicators (Experiment B) Rather Than Lifestyle (Experiment A)

`BMI` ($\text{kg/m}^2$ computed from self-reported height and weight) is an **anthropometric physiological indicator**, not a direct voluntary behavior. Although diet and physical activity influence body weight over time, `BMI` is also shaped by genetics, age, medications, and metabolic state, and sits downstream of long-term behavioral habits alongside `HighBP` and `HighChol`.

### Primary Experimental Feature Groups (Demographically Adjusted)

To compare lifestyle and health indicators fairly without confounding by age, sex, education, or income, the **primary experimental comparison** holds the `4` demographic/socioeconomic covariates (`D`) constant across all three tracks:

1. **Experiment A — Lifestyle + Demographics (`9` features = `L + D`):**
   - `Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`, `Age`, `Sex`, `Education`, `Income`
   - *Observed unique feature profiles in dataset:* `17,820`
2. **Experiment B — Health Indicators + Demographics (`16` features = `H + D`):**
   - `HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, `BMI`, `Age`, `Sex`, `Education`, `Income`
   - *Observed unique feature profiles in dataset:* `193,706`
3. **Experiment C — Combined Features (`21` features = `L + H + D`):**
   - All `21` features: `Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`, `HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, `BMI`, `Age`, `Sex`, `Education`, `Income`
   - *Observed unique feature profiles in dataset:* `227,908`

### Reference Baseline & Unadjusted Ablation (Secondary Reference)

To quantify how much signal comes from demographics alone versus behaviors/health indicators alone, Phase 2 will also report:
- **Baseline D0 (Demographics-only, `4` features):** `Age`, `Sex`, `Education`, `Income`
- **Unadjusted A0 (Lifestyle-only, `5` features):** `Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump` *(note: only `2^5 = 32` unique discrete feature profiles exist across all `253,680` rows)*
- **Unadjusted B0 (Health-indicators-only, `12` features):** all `12` features in `H` (`69,731` unique profiles)

---

## 4. Demographic Adjustment Strategy

`Age`, `Sex`, `Education`, and `Income` are non-behavioral demographic and socioeconomic covariates that correlate strongly with both health status (`Age`–`HighBP`: `rho = 0.3445`; `Income`–`GenHlth`: `rho = -0.3543`) and reported behaviors.

- **Design Decision:** Include `D = {Age, Sex, Education, Income}` as a **common demographic adjustment set** in Primary Experiments **A**, **B**, and **C**, supplemented by **D0**, **A0**, and **B0** reference benchmarks.
- **Rationale:**
  1. Comparing **A** (`L+D`), **B** (`H+D`), and **C** (`L+H+D`) against **D0** (`D`) isolates the **incremental predictive lift** of lifestyle (`A - D0`), health indicators (`B - D0`), and their synergy (`C - A` and `C - B`) at fixed demographic composition.
  2. Without demographics, Experiment A (`5` binary flags) collapses `253,680` respondents into only `32` unique profiles, creating extreme representational coarseness that unfairly penalizes lifestyle features relative to `12` richer clinical/health variables.
- **Consequence for Interpretation:** Primary Experiment A measures *lifestyle classification conditional on demographics*, not lifestyle in isolation. Any claim about lifestyle-only performance must explicitly reference both **A0** (unadjusted) and **A vs. D0** (incremental beyond demographics).

---

## 5. Duplicate-Record Investigation Findings

Direct inspection of `data/raw/diabetes_health_indicators.csv` (`253,680` rows) revealed the following verified structure:

| Metric | Verified Count | Share / Notes |
|---|---|---|
| **Total rows** | `253,680` | `218,334` class `0` (`86.07%`), `35,346` class `1` (`13.93%`) |
| **Unique 22-column `(X, y)` rows** | `229,474` | `194,377` class `0`, `35,097` class `1` (`15.2945%` positive) |
| **Exact `(X, y)` duplicates beyond first occurrence** | `24,206` | `9.5419%` of total rows (`23,957` in class `0` vs. `249` in class `1`) |
| **Unique 21-feature vectors `X`** | `227,908` | `192,811` pure `y=0` (`214,802` rows); `33,531` pure `y=1` (`33,660` rows) |
| **Feature vectors `X` appearing `> 1` time** | `12,228` profiles | Span `38,000` rows (`25,772` extra rows beyond first occurrence; max single profile count = `59`) |
| **Conflicting-label `X` profiles (both `y=0` and `y=1`)** | `1,566` profiles | Span `5,218` rows (`2.06%` of dataset: `3,532` with `y=0` and `1,686` with `y=1`) |
| **Irreducible conflict floor (`sum min(pos, neg)`)** | `1,640` rows | `0.65%` of dataset cannot be separated by any deterministic function of the 21 features |

### Key Implications

1. **Duplicates Are Not Proven Errors:** The dataset lacks respondent identifiers (UCI's `ID` is a sequential `0..253,679` index). Because `18` of `21` features are binary or coarsely bucketed, distinct respondents—especially healthy respondents—frequently share identical survey vectors.
2. **Severe Class Concentration:** `98.97%` of exact `(X, y)` duplicate rows (`23,957 / 24,206`) occur in class `0`. Blindly deleting duplicates (Option B) increases positive-class prevalence from `13.93%` to `15.29%`, artificially distorting the survey's natural base rate.
3. **Random Row Splitting Causes Substantial Leakage:** A simulation of a standard stratified `70% / 15% / 15%` row-level random split (`seed = 42`) showed:
   - **`4,981 / 38,052` (`13.09%`)** validation rows and **`4,943 / 38,052` (`12.99%`)** test rows had an **exact 21-feature match** in the training set.
   - **`4,667 / 38,052` (`12.26%`)** validation rows and **`4,620 / 38,052` (`12.14%`)** test rows had an **exact 22-column `(X, y)` copy** in the training set.
4. **Conflicting Labels Define a Hard Noise Floor:** Across `1,566` identical 21-feature profiles (`5,218` rows), both `Diabetes_binary = 0` and `Diabetes_binary = 1` occur—reflecting unmeasured clinical/genetic variance and undiagnosed diabetes. Even under Option B (dropping exact `(X, y)` duplicates), those `1,566` profiles remain as `3,132` contradictory pairs (`229,474 - 227,908 = 1,566`).

### Primary vs. Sensitivity Strategy

- **Primary Strategy (Option A — Retain All Observations + Group-Aware Splitting):** Retain all `253,680` rows to preserve natural BRFSS prevalence (`13.93%`) and population weighting, while assigning all occurrences of any identical 21-feature profile `X` to the **same** partition (`train`, `val`, or `test`).
- **Sensitivity Strategy (Option B — Exact `(X, y)` Deduplicated Dataset):** Evaluate the `229,474`-row deduplicated dataset (still grouped by 21-feature profile `X` so the `1,566` conflicting pairs cannot straddle partitions) to confirm that experiment rankings (`A` vs `B` vs `C`) are robust to profile multiplicity.

---

## 6. Data-Leakage Considerations

### 1. Partition & Preprocessing Leakage
- **Duplicate-Profile Leakage:** Prevented by grouping splits on the 21-feature profile ID (`0` cross-split profile overlap).
- **Preprocessing Leakage:** Imputers, scalers, encoders, and any future feature transformations must fit **exclusively on the training split** inside `sklearn.pipeline.Pipeline` objects.
- **Threshold Leakage:** Classification decision thresholds must be tuned **only on validation predictions**, never on the held-out test set.

### 2. Target / Post-Diagnosis Indicator Leakage (Conceptual Survey Leakage)
Several variables in Experiment B reflect **healthcare utilization, post-diagnosis management, or downstream functional impairment** rather than strictly upstream pre-diagnosis risk:

- **`CholCheck` (Highest Concern):** `96.27%` overall prevalence, with `14.37%` target rate when `1` vs. `2.54%` when `0`. Patients receiving clinical diabetes care almost universally undergo cholesterol monitoring; thus `CholCheck` partly leaks active medical engagement/diagnosis.
- **`AnyHealthcare` (`14.06%` vs `11.45%`) & `NoDocbcCost` (`17.52%` vs `13.60%`):** Capture insurance coverage and cost barriers to medical care (which affect whether diabetes has been diagnosed) rather than physiological status.
- **`GenHlth`, `DiffWalk`, `PhysHlth`:** Strongly associated with `Diabetes_binary` (`GenHlth rho = 0.2877`, `DiffWalk rho = 0.2183`), yet may capture perceived health decline or complications *after* diabetes onset as well as comorbid burden.

**Sensitivity Protocol:** Define two sensitivity variants alongside Primary Experiments B and C:
- **Variant S1 (Healthcare-Utilization Excluded):** Remove `{CholCheck, AnyHealthcare, NoDocbcCost}` (`9` features remaining in `H_S1`).
- **Variant S2 (Strict Downstream-Burden Excluded):** Also remove `{GenHlth, DiffWalk, PhysHlth}` (`6` features remaining in `H_S2`: `HighBP`, `HighChol`, `Stroke`, `HeartDiseaseorAttack`, `BMI`, `MentHlth`) to test how much of `B` and `C`'s performance relies on potentially downstream indicators.

---

## 7. Proposed Splitting Strategy

### Three-Way Partition Design

- **Split Proportions:** **`70%` Train / `15%` Validation / `15%` Test** (`14 / 3 / 3` across 20 stratified group buckets).
  - *Rationale:* With `253,680` rows (`35,346` positives), `15%` provides ~`37,900` rows (~`5,290` positive cases) each in validation and test—large enough for tight confidence intervals on PR-AUC, ROC-AUC, subgroup calibration, and threshold selection, while retaining ~`177,900` rows (~`24,760` positives) for training and k-fold cross-validation within `train`.
- **Shared Locked Partition Across All Experiments:** Group on the **full 21-feature profile ID** (`227,908` groups) once and reuse the exact same `train` / `val` / `test` indices across Experiments A, B, C, D0, A0, B0, and Sensitivity Variants S1/S2 so all comparisons evaluate on the exact same held-out records.
- **Group-Aware Stratification:** Stratify groups by `(label_type: pure-0 / pure-1 / mixed, group_size_bin)` with fixed `RANDOM_SEED = 42` before assigning groups to `train` (`14/20`), `val` (`3/20`), and `test` (`3/20`).
- **Verified Feasibility Check on Raw CSV (`seed = 42`):**
  - **Train:** `177,902` rows (`70.13%`), `159,562` unique profiles, `24,762` positive (`13.919%`)
  - **Validation:** `37,911` rows (`14.94%`), `34,176` unique profiles, `5,293` positive (`13.962%`)
  - **Test:** `37,867` rows (`14.93%`), `34,170` unique profiles, `5,291` positive (`13.973%`)
  - **Cross-split 21-feature profile overlap:** **`0` (`train ∩ val = 0`, `train ∩ test = 0`, `val ∩ test = 0`)**.
- **Test-Set Isolation & Resampling Rule:**
  - The `test` partition remains strictly untouched until final evaluation of locked pipelines.
  - **No SMOTE, oversampling, undersampling, imputation, or scaling** may occur before splitting; any class-weighting or resampling experiments in Phase 2 must apply strictly inside training folds.

---

## 8. Preprocessing Decisions

All transformations will be implemented inside `sklearn.compose.ColumnTransformer` and `sklearn.pipeline.Pipeline`, fitted **only on training data**.

| Variable Group | Columns | Missing-Value Guard | Logistic Regression Pipeline | Tree-Based Models Pipeline |
|---|---|---|---|---|
| **Binary (`14`)** | `HighBP`, `HighChol`, `CholCheck`, `Smoker`, `Stroke`, `HeartDiseaseorAttack`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`, `AnyHealthcare`, `NoDocbcCost`, `DiffWalk`, `Sex` | `SimpleImputer(strategy="most_frequent")` | Pass through as numeric `{0, 1}` (preserves odds-ratio interpretation; optional scaling checked in CV) | Pass through as `{0, 1}` |
| **Ordinal (`4`)** | `Age` (`1–13`), `Education` (`1–6`), `Income` (`1–8`), `GenHlth` (`1–5`) | `SimpleImputer(strategy="most_frequent")` | `OneHotEncoder(handle_unknown="ignore", drop=None)` (avoids forcing linear spacing on non-interval brackets and captures non-monotonic tails such as `Age 80+`) | Native ordered integer codes (`1..K`); no one-hot expansion or scaling needed |
| **Anthropometric (`1`)** | `BMI` (`12–98`) | `SimpleImputer(strategy="median")` | `StandardScaler()` (primary) + sensitivity check with `RobustScaler()` / training-fit winsorization (`1%`/`99%`) for extreme self-reported tail (`68` rows `<15`, `805` rows `>60`) | Raw `BMI` passed directly; trees are invariant to monotonic scaling and robust to tail values |
| **Zero-Inflated Counts (`2`)** | `MentHlth` (`0–30`), `PhysHlth` (`0–30`) | `SimpleImputer(strategy="median")` | `StandardScaler()` + engineered indicator check (`>0` days and `>=14` frequent-distress days) inside pipeline to address `69.25%` / `63.09%` zero-inflation and `5/10/15/20/30` heaping | Raw `0–30` counts passed directly; trees split naturally at `0` and `14` |

### Explicit Domain & Outlier Rules
- **No Arbitrary Record Deletion:** Extreme but valid survey codes (e.g., `BMI = 12` or `BMI = 98`) are retained; domain assertions (`0/1`, `BMI in [10, 100]`, `GenHlth in [1, 5]`, `MentHlth/PhysHlth in [0, 30]`, `Age in [1, 13]`, `Education in [1, 6]`, `Income in [1, 8]`) validate schema integrity without dropping valid respondents.
- **No Unchecked Continuous Assumption on Ordinals:** `Age`, `Education`, `Income`, and `GenHlth` are never treated as true linear interval variables in linear models without comparing against one-hot encoding.

---

## 9. Evaluation Methodology

### Why Accuracy Alone Is Insufficient

With `86.07%` negative cases (`Diabetes_binary = 0`), a naive majority-class baseline predicting `0` for every respondent achieves **`86.07%` accuracy** while achieving **`0.00` recall** on prediabetes/diabetes (`35,346` missed cases). Accuracy also ignores probability ranking and calibration.

### Required Evaluation Metric Suite

1. **Threshold-Independent Ranking Metrics:**
   - **PR-AUC (Average Precision):** Primary imbalance-sensitive ranking metric (baseline = `0.1393`, the positive class prevalence).
   - **ROC-AUC:** Overall discrimination across operating thresholds (reported alongside PR-AUC).
2. **Calibration & Probability Quality:**
   - **Brier Score** and **Calibration Curves (Reliability Diagrams):** Crucial for risk-assessment screening where predicted probabilities represent estimated risk rather than hard labels alone.
3. **Threshold-Dependent Clinical/Screening Metrics (at Validation-Selected Threshold):**
   - **Recall / Sensitivity** (true positive rate — critical for screening)
   - **Precision (Positive Predictive Value)**
   - **Specificity** (true negative rate)
   - **F1-Score** (harmonic mean of precision and recall)
   - **Balanced Accuracy** (`(Sensitivity + Specificity) / 2`)
   - **Full Confusion Matrix** (`TP`, `FP`, `TN`, `FN`)

### Validation-Only Threshold Selection Strategy

- Default `0.50` probability cutoffs under-predict the `13.93%` minority class unless probabilities are rescaled or thresholds are tuned.
- **Protocol:**
  1. Fit candidate models and calibration curves using `train` (with 5-fold `StratifiedGroupKFold` on `train` for hyperparameter tuning).
  2. Select the operating probability threshold $\tau^*$ **exclusively on the `val` set** (reporting both the **F1-maximizing threshold** and a **screening-oriented sensitivity-target threshold**, e.g., minimum recall $\ge 0.75$ or Youden's $J$, clearly specified before looking at test).
  3. Freeze model weights, preprocessing transformers, and $\tau^*$, then evaluate **once** on `test`. Never adjust $\tau^*$ based on `test` metrics.

---

## 10. Experimental Comparison Plan

| Experiment ID | Feature Set | # Features | Purpose in Research Design |
|---|---|---|---|
| **D0** | Demographics only (`D`) | `4` | Reference demographic baseline |
| **A0** | Lifestyle only (`L`, unadjusted) | `5` | Unadjusted behavioral signal reference |
| **B0** | Health indicators only (`H`, unadjusted) | `12` | Unadjusted clinical/health signal reference |
| **A (Primary)** | Lifestyle + Demographics (`L + D`) | `9` | Primary lifestyle track (fairly adjusted) |
| **B (Primary)** | Health Indicators + Demographics (`H + D`) | `16` | Primary health-indicator track (fairly adjusted) |
| **C (Primary)** | Combined (`L + H + D`) | `21` | Primary combined track testing incremental lift over A and B |
| **B-S1 / C-S1** | Drop `{CholCheck, AnyHealthcare, NoDocbcCost}` | `13` / `18` | Sensitivity to healthcare-utilization / monitoring leakage |
| **B-S2 / C-S2** | Also drop `{GenHlth, DiffWalk, PhysHlth}` | `10` / `15` | Sensitivity to potentially downstream symptom/status indicators |
| **Dedup Sensitivity** | Re-run Primary A, B, C on `229,474` deduplicated `(X, y)` rows | `9 / 16 / 21` | Sensitivity to exact duplicate survey profiles |

Across each experiment, evaluate at least one linear baseline (**Logistic Regression** with class-balance weighting sensitivity) and one non-linear tree-based family (**HistGradientBoostingClassifier / Random Forest / LightGBM-style GBDT**) using identical splits and metric suites.

---

## 11. Limitations and Assumptions

1. **Cross-Sectional Association Only:** Survey answers and diabetes status were recorded simultaneously; improved classification from `L + H + D` cannot prove causal mechanisms or predict future incidence.
2. **Combined Target Noise:** Merging prediabetes and diabetes (`Diabetes_binary = 1`) and relying on self-report leaves undiagnosed individuals in class `0` and introduces the `1,566`-profile label-conflict floor (`0.65%` irreducible error).
3. **Adult-Only U.S. BRFSS Sample:** Excludes `<18` populations and over-represents older, higher-income, college-educated respondents; external clinical validation is required before real-world deployment.
4. **Independence Assumption Beyond Profile Grouping:** While grouping by 21-feature profiles eliminates exact duplicate leakage, distinct respondents with nearly identical features still share survey-era correlations.

---

## 12. Final Implementation Checklist (Ready for Phase 2, Step 2)

- [ ] Lock `RANDOM_SEED = 42` and implement reproducible 21-feature profile-grouped `70% / 15% / 15%` splitter (`src/data/split_dataset.py` or equivalent) with automated assertion that cross-split profile overlap equals `0`.
- [ ] Save split indices/metadata cleanly under `data/processed/` (keeping `data/raw/diabetes_health_indicators.csv` immutable and ignored by Git).
- [ ] Implement shared feature-group constants (`L`, `H`, `D`, `S1`, `S2`) with unit tests verifying all `21` features are accounted for without typos or target leakage.
- [ ] Build model-specific `ColumnTransformer` preprocessing pipelines (Linear/LR vs. Tree-based) fitted strictly on `train`.
- [ ] Implement imbalance-aware evaluation module (PR-AUC, ROC-AUC, Brier score, calibration curve, confusion matrix, sensitivity, specificity, precision, F1, balanced accuracy) and validation-only threshold selection.
- [ ] Execute Primary Experiments (`D0`, `A`, `B`, `C`), unadjusted ablations (`A0`, `B0`), leakage sensitivities (`S1`, `S2`), and duplicate sensitivity (`Option B`) without touching `test` until final locked evaluation.
