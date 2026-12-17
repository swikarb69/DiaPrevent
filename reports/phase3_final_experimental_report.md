# DiaPrevent — Phase 3 Final Experimental Research Report

**Project:** DiaPrevent — AI-Assisted Diabetes Risk Assessment and Preventive Health Platform  
**Repository:** https://github.com/swikarb69/DiaPrevent  
**Report File:** `reports/phase3_final_experimental_report.md`  
**Phase Status:** Phases 1–3 Complete (Dataset Acquisition, Preprocessing & Dual-Control Splitting, Modeling, Statistical Testing, Calibration & SHAP Explainability)  
**Baseline Protocol Authority:** `reports/phase2_research_protocol.md` and `reports/phase3_modeling_protocol.md`  
**Random Seed:** `42`  

---

## 1. Abstract

Early awareness of diabetes-related risk factors can support preventive lifestyle counseling and targeted metabolic screening, yet self-reported public health surveys combine heterogeneous behavioral, clinical, and socioeconomic signals under strong class imbalance. This study investigates the research question: *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"* Using the official UCI CDC Diabetes Health Indicators dataset (ID `891`, DOI `10.24432/C53919`, `253,680` U.S. adult Behavioral Risk Factor Surveillance System [BRFSS] 2014 records, `21` predictors), where `Diabetes_binary = 1` combines prediabetes and diabetes (`13.93%` positive), we implement a leakage-controlled Dual-Control group-aware `70/15/15` split (`177,902` train, `37,911` validation, `37,867` locked test; `0` cross-split 21-feature overlap). Across `10` primary experiments (`D0`, `A0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2`), `6` zero-overlap own-signature sensitivity splits, and a `229,474`-row exact `(X, y)` deduplicated split, we compare pre-specified hyperparameter grids of Logistic Regression, Random Forest, and XGBoost selected strictly on validation Precision–Recall AUC (PR-AUC), with operating thresholds ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$) frozen prior to single-pass test evaluation.

On the identical primary test set (`n = 37,867`), combined features (`C = L+H+D`) achieved the highest discrimination under XGBoost (`PR-AUC = 0.4383 [0.4263, 0.4503]`, `ROC-AUC = 0.8311 [0.8257, 0.8364]`, vs. `0.1397` prevalence baseline). Stratified paired bootstrap tests (`B = 1,000`, $m = 24$ Holm–Bonferroni) confirm that health indicators dominate classification (`C vs. A`: `+0.1536` to `+0.1694` PR-AUC, `p_holm = 0.0240`), whereas adding `5` binary lifestyle variables on top of health indicators and demographics (`C vs. B`) yields statistically significant but practically modest PR-AUC gains in XGBoost (`+0.0038 [+0.0012, +0.0064]`, `p_holm = 0.0360`) and Logistic Regression (`+0.0028 [+0.0014, +0.0044]`, `p_holm = 0.0240`), and is non-significant in Random Forest (`+0.0027`, `p_holm = 0.1000`). Both tree ensembles significantly outperform Logistic Regression on `B` and `C` (`+0.0200` to `+0.0224` PR-AUC, `p_holm = 0.0240`), while test PR-AUC differences between XGBoost and Random Forest (`+0.0014` to `+0.0026`) are not statistically significant (`p_holm >= 0.2160`). Unweighted `XGBoost C` exhibits strong native calibration (`Brier = 0.0966`, uniform `ECE = 0.0052`, slope `0.9973`), whereas cost-weighted winners (`scale_pos_weight = 6.1845`, e.g., `XGBoost C-S2` `Brier = 0.1827`) shift mean probabilities upward (`0.3921`) via prior-odds offset (`+ln(6.1845)`). Interventional SHAP (`n = 1,000` / `250`) shows `GenHlth`, `Age`, `BMI`, `HighBP`, and `HighChol` drive predictions across all three families, with lifestyle attribution shrinking from `~25%–27%` in `A` (`L+D`) to `~4%–7%` in `C` (`L+H+D`). Because BRFSS is cross-sectional, self-reported, adult-only (`18+`), and merges prediabetes with diabetes, these findings quantify cross-sectional statistical association and survey screening utility rather than future diabetes onset, causal risk factors, pediatric validity, or clinical diagnosis.

---

## 2. Introduction

Diabetes and prediabetes represent major, intertwined public health burdens among adults. According to the Centers for Disease Control and Prevention (CDC) *National Diabetes Statistics Report* [1], approximately `12%–15%` of U.S. adults have diabetes—with roughly `23%–27%` of cases remaining undiagnosed—and approximately `38%` of U.S. adults meet criteria for prediabetes, with prevalence climbing substantially in older age cohorts (`>= 65` years). Earlier recognition of individuals carrying elevated metabolic risk enables timely laboratory confirmation (HbA1c or fasting plasma glucose) and preventive lifestyle interventions before macrovascular and microvascular complications progress.

Machine learning applied to accessible population health surveys offers a low-cost mechanism for exploring population-level risk stratification and hypothesis generation without immediate laboratory testing. However, survey-based health classification poses substantial methodological pitfalls: severe class imbalance renders overall accuracy misleading; self-reported indicators blend modifiable health behaviors (`L`), proximal health status (`H`), healthcare utilization (`CholCheck`, `AnyHealthcare`), and socioeconomic context (`D`); duplicate low-dimensional covariate profiles can inflate naive random cross-validation; and cost-sensitive imbalance weights distort probability calibration. Furthermore, discriminative performance on retrospective survey data does not by itself establish clinical usefulness or prospective predictive validity.

Investigating lifestyle indicators, clinical/health indicators, and demographics jointly across distinct model families—an interpretable linear baseline (Logistic Regression [2]), a variance-reducing non-linear ensemble (Random Forest [3]), and a regularized gradient-boosted tree model (XGBoost [4])—allows us to test both *whether* behavioral variables carry incremental signal beyond health status and *how* linear versus tree-based architectures exploit correlated survey predictors.

---

## 3. Research Objectives and Questions

### Primary Research Question

> *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"*

### Supporting Objectives & Boundary Between Performance and Clinical Utility

1. **Demographic Confounding Control:** Isolate incremental predictive lift of lifestyle (`A vs. D0`) and health indicators (`B vs. D0`) and their combination (`C vs. A`, `C vs. B`) while holding demographic/socioeconomic covariates (`D = {Age, Sex, Education, Income}`) fixed.
2. **Leakage & Generalization Stress Testing:** Evaluate robustness under exclusion of healthcare-utilization flags (`S1`) and downstream symptom/general-health variables (`S2`), under zero reduced-signature cross-split overlap (`mode="sensitivity"`), and after removing exact `(X, y)` survey duplicates (`mode="dedup"`).
3. **Imbalance-Aware Ranking, Thresholding & Calibration:** Assess threshold-free ranking (PR-AUC, ROC-AUC), validation-frozen operating points ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$), formal paired inference with Holm–Bonferroni family-wise error rate control [5], native probability calibration, and SHAP attributions [6].
4. **Predictive Performance vs. Clinical Usefulness:** Higher PR-AUC or statistical significance on a `37,867`-row test split demonstrates improved cross-sectional rank discrimination within U.S. BRFSS adults; it does **not** demonstrate prospective incidence prediction, clinical sensitivity against laboratory fasting glucose/HbA1c, or readiness for unsupervised patient triage.

---

## 4. Dataset Description

All experiments use the official **CDC Diabetes Health Indicators** dataset retrieved directly from the UCI Machine Learning Repository (`ucimlrepo.fetch_ucirepo(id=891)`, DOI `10.24432/C53919`, upstream source CDC BRFSS 2014 annual survey [7], [8], [9]). Raw data is persisted locally as `data/raw/diabetes_health_indicators.csv` (`253,680` rows × `22` columns, SHA-256 `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`) and excluded from Git tracking via `.gitignore`.

### Target Variable & Scope Restrictions

- **`Diabetes_binary = 0` (No diabetes):** `218,334` observations (`86.0667%`).
- **`Diabetes_binary = 1` (Prediabetes or diabetes):** `35,346` observations (`13.9333%`), yielding a **`6.18 : 1`** majority-to-minority imbalance ratio.
- **Exact Target Meaning:** `Diabetes_binary = 1` **combines prediabetes and diagnosed diabetes** without separating prediabetes, Type 1 diabetes, Type 2 diabetes, or prior gestational diabetes. Because BRFSS captures predictors and diabetes status simultaneously in telephone interviews with non-institutionalized U.S. adults aged `18+` (`Age = 1` corresponds to `18–24` years), **models perform cross-sectional diabetes-status classification and do not predict future diabetes onset**.

### Feature Inventory (`21` Predictors)

All `21` predictors are `int64` survey variables partitioned into `14` binary indicators (`{0, 1}`), `4` encoded ordinal brackets (`GenHlth`, `Age`, `Education`, `Income`), and `3` discrete numerical/count measurements (`BMI`, `MentHlth`, `PhysHlth`), documented completely in [dataset_profile.md](dataset_profile.md):

| Block | Feature | Meaning & Measurement Scale (UCI / CDC BRFSS) | Range / Values | Primary Measurement Limitation |
|---|---|---|---|---|
| **L** | `Smoker` | Smoked $\ge 100$ cigarettes in lifetime (binary) | `{0, 1}` | Lifetime threshold; conflates former & current smokers |
| **L** | `PhysActivity` | Leisure physical activity in past 30 days (binary) | `{0, 1}` | Excludes occupational activity, duration & intensity |
| **L** | `Fruits` | Consume fruit $\ge 1$ time/day (binary) | `{0, 1}` | Omits serving size, glycemic load & added sugar |
| **L** | `Veggies` | Consume vegetables $\ge 1$ time/day (binary) | `{0, 1}` | Binary frequency cutoff; no portion detail |
| **L** | `HvyAlcoholConsump` | Men $>14$ / women $>7$ drinks/week (binary) | `{0, 1}` | Self-reported; subject to post-diagnosis abstention bias |
| **H** | `HighBP` | Ever told blood pressure is high (binary) | `{0, 1}` | Depends on prior clinical screening & self-recall |
| **H** | `HighChol` | Ever told blood cholesterol is high (binary) | `{0, 1}` | Depends on prior lipid testing & recall |
| **H** | `CholCheck` | Cholesterol check within past 5 years (binary) | `{0, 1}` | Healthcare-utilization / clinical-engagement indicator |
| **H** | `Stroke` | Ever told had a stroke (binary) | `{0, 1}` | Macrovascular comorbidity; no timing relative to diabetes |
| **H** | `HeartDiseaseorAttack` | Coronary heart disease (CHD) or MI (binary) | `{0, 1}` | Comorbidity; no temporal precedence |
| **H** | `GenHlth` | Self-rated health (`1` Excellent to `5` Poor, ordinal) | `1..5` | Ordinal subjective rating, non-interval & post-diagnosis sensitive |
| **H** | `MentHlth` | Days mental health not good in past 30 days (count) | `0..30` | Self-reported; `69.25%` zeros & rounding at `5/10/15/20/30` |
| **H** | `PhysHlth` | Days physical health not good in past 30 days (count) | `0..30` | Self-reported; `63.09%` zeros & rounding at `5/10/15/20/30` |
| **H** | `DiffWalk` | Serious difficulty walking or climbing stairs (binary) | `{0, 1}` | Functional impairment; potentially downstream |
| **H** | `AnyHealthcare` | Any healthcare insurance coverage (binary) | `{0, 1}` | Access/coverage proxy enabling formal diagnosis |
| **H** | `NoDocbcCost` | Could not see doctor due to cost in past 12 months (binary) | `{0, 1}` | Financial barrier proxy affecting diagnosis likelihood |
| **H** | `BMI` | Derived BMI ($\text{kg/m}^2$, discrete integer) | `12..98` | Self-reported height/weight tail (`805` rows $>60$, `68` $<15$) |
| **D** | `Age` | 13-level adult age bracket (`1`: 18–24 ... `13`: 80+, ordinal) | `1..13` | Excludes `<18`; non-uniform intervals |
| **D** | `Sex` | Respondent sex (`0` Female, `1` Male, binary) | `{0, 1}` | Binary survey encoding |
| **D** | `Education` | 6-level education attainment (`EDUCA`, ordinal) | `1..6` | Socioeconomic proxy; non-interval brackets |
| **D** | `Income` | 8-level household income (`INCOME2`, ordinal) | `1..8` | Unequal dollar bracket widths (`<$10k` to `>=$75k`) |

---

## 5. Data Quality and Exploratory Analysis

Exhaustive Phase 1 exploratory checks (`notebooks/01_dataset_exploration.ipynb`) and Phase 2 duplicate audits (`src/data/duplicates.py`, `src/data/validation.py`) established the empirical properties of the raw table:

1. **Completeness & Domain Bounds:** `0` missing values across all `253,680 × 22` cells (`100%` non-null) and `0` out-of-range entries under CDC codebook bounds (`0/1` binaries, `GenHlth` in `[1,5]`, `MentHlth`/`PhysHlth` in `[0,30]`, `Age` in `[1,13]`, `Education` in `[1,6]`, `Income` in `[1,8]`, `BMI` in `[12,98]`).
2. **Duplicate Profiles vs. Respondent Identity (`24,206` Duplicate Rows):**
   - Across `253,680` rows, there are **`229,474`** unique 22-column `(X, y)` records (`24,206` exact duplicates beyond the first occurrence = `9.5419%`), heavily concentrated in class `0` (`23,957` in `y=0` vs. `249` in `y=1`, or `98.97%` in class `0`).
   - Across the `21` predictors alone, there are **`227,908`** unique feature profiles (`12,228` repeated profiles spanning `38,000` rows, max multiplicity `59`).
   - Critically, **`1,566` identical 21-feature profiles** (`5,218` rows; `3,532` with `y=0`, `1,686` with `y=1`) exhibit **conflicting target labels**, imposing an irreducible Bayes conflict floor of `1,640` rows (`0.65%`) that no deterministic function of the `21` features can separate.
   - **No Respondent Identifiers:** UCI's `ID` column is a sequential row index (`0..253,679`), not a persistent person ID. Because `18` of `21` features are binary or coarse ordinal categories, distinct U.S. adults—particularly healthy respondents—naturally share identical answer profiles. Therefore, **repeated survey profiles cannot be labeled erroneous, and true respondent-level leakage cannot be proven or ruled out**.
3. **Subgroup & Univariate Findings:**
   - **Anthropometric & Health-Day Skew:** Overall `BMI` has mean `28.38`, median `27.0`, and skewness `2.12` (mean `31.94` for `y=1` vs. `27.81` for `y=0`). `MentHlth` (`69.25%` zeros) and `PhysHlth` (`63.09%` zeros) show strong zero inflation and response heaping at `5`, `10`, `15`, `20`, and `30` days.
   - **Prevalence Gradients:** Target prevalence rises monotonically from `1.37%` (`Age = 1`) to `21.85%` (`Age = 11`, tapering to `18.48%` at `Age = 13`) and from `2.52%` (`GenHlth = 1`) to `37.89%` (`GenHlth = 5`), while declining with `Income` (`26.19%` at `Income = 2` vs. `7.96%` at `Income = 8`).
   - **Binary Risk Contrasts (`Feature=1` vs. `0`):** Positive target prevalence is elevated for `HeartDiseaseorAttack` (`32.97%` vs. `11.95%`), `DiffWalk` (`30.75%` vs. `10.53%`), `Stroke` (`31.75%` vs. `13.18%`), `HighBP` (`24.45%` vs. `6.04%`), `HighChol` (`22.01%` vs. `7.98%`), and `CholCheck` (`14.37%` vs. `2.54%`), whereas `HvyAlcoholConsump = 1` exhibits a *lower* cross-sectional target rate (`5.84%` vs. `14.42%`), likely reflecting post-diagnosis lifestyle change or reporting artifacts.
4. **Cross-Sectional Spearman Correlations (`rho` across `n = 253,680`):**
   - Leading associations with `Diabetes_binary`: `GenHlth` (`+0.2877`), `HighBP` (`+0.2631`), `BMI` (`+0.2263`), `DiffWalk` (`+0.2183`), `HighChol` (`+0.2003`), `Age` (`+0.1777`), `HeartDiseaseorAttack` (`+0.1773`), and `Income` (`-0.1633`).
   - Strong inter-predictor collinearity clusters: `Income`–`Education` (`+0.4520`), `PhysHlth`–`GenHlth` (`+0.4518`), `DiffWalk`–`GenHlth` (`+0.4228`), `DiffWalk`–`PhysHlth` (`+0.4150`), and `Age`–`HighBP` (`+0.3445`).

---

## 6. Feature Engineering and Experimental Groups

All `21` predictors are partitioned cleanly in `src/data/feature_groups.py` into three non-overlapping domain blocks (`5 + 12 + 4 = 21`) with explicit identifier exclusion guards (`IDENTIFIER_COLS = {row_id, source_row_id, dedup_row_id, group_id, ID}`):

- **Lifestyle & Behavioral (`L`, `5` features):** `Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`.
- **Health & Anthropometric Indicators (`H`, `12` features):** `HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, `BMI`. *(Note: `BMI` is modeled as an anthropometric indicator in `H` rather than a voluntary daily behavior because it reflects multi-factorial physiological state alongside hypertension and dyslipidemia.)*
- **Demographics & Socioeconomic Context (`D`, `4` features):** `Age`, `Sex`, `Education`, `Income`.

```mermaid
flowchart LR
    subgraph Blocks["Approved Predictor Blocks (21 Total)"]
        L["L: Lifestyle (5)<br/>Smoker, PhysActivity, Fruits,<br/>Veggies, HvyAlcoholConsump"]
        H["H: Health Indicators (12)<br/>HighBP, HighChol, CholCheck, Stroke,<br/>CHD/MI, GenHlth, MentHlth, PhysHlth,<br/>DiffWalk, AnyHealthcare, NoDocbcCost, BMI"]
        D["D: Demographics (4)<br/>Age, Sex, Education, Income"]
    end

    D --> D0["D0 (4)<br/>Baseline"]
    L --> A0["A0 (5)<br/>Unadjusted"]
    H --> B0["B0 (12)<br/>Unadjusted"]
    L & D --> A["A = L+D (9)<br/>Primary Lifestyle"]
    H & D --> B["B = H+D (16)<br/>Primary Health"]
    L & H & D --> C["C = L+H+D (21)<br/>Primary Combined"]

    H -->|"Drop S1 (3 healthcare)"| HS1["H_S1 (9)"]
    HS1 & D --> BS1["B-S1 (13)"]
    L & HS1 & D --> CS1["C-S1 (18)"]

    HS1 -->|"Drop S2 (+3 downstream)"| HS2["H_S2 (6)"]
    HS2 & D --> BS2["B-S2 (10)"]
    L & HS2 & D --> CS2["C-S2 (15)"]
```
*Diagram 1: Domain feature blocks and the 10 pre-registered experimental configurations (`src/data/feature_groups.py`).*

### Sensitivity Exclusions (`S1` and `S2`)

- **Variant `S1` (Healthcare-Utilization Exclusion):** Drops `S1_HEALTHCARE_DROP = {CholCheck, AnyHealthcare, NoDocbcCost}` (`9` features remaining in `H_S1`) because routine cholesterol checking (`96.27%` prevalence) and healthcare insurance/cost access reflect clinical contact and likelihood of prior diagnosis rather than strictly physiological risk.
- **Variant `S2` (Strict Downstream-Burden Exclusion):** Additionally drops `{GenHlth, DiffWalk, PhysHlth}` (`S2_DOWNSTREAM_DROP` = `6` features dropped; `6` remaining in `H_S2`: `HighBP`, `HighChol`, `Stroke`, `HeartDiseaseorAttack`, `BMI`, `MentHlth`) to quantify sensitivity to potentially post-diagnosis perceived health decline and mobility complications.

| Experiment ID | Formula | # Feats | Primary Split (`C`-Grouped) | Own-Sig Sensitivity Split | Dedup (`dedup_c`) Track | Role in Study |
|---|---|---:|---|---|---|---|
| `D0` | `D` | `4` | Yes (`37,867` test) | No (`1,128` grid) | — | Demographic adjustment baseline |
| `A0` | `L` | `5` | Yes (`37,867` test) | No (`32` grid) | — | Unadjusted lifestyle reference |
| `B0` | `H` | `12` | Yes (`37,867` test) | No (ref baseline) | — | Unadjusted health reference |
| `A` | `L + D` | `9` | Yes (`37,867` test) | Yes (`39,310` test) | Yes (`34,416` test) | Primary lifestyle track |
| `B` | `H + D` | `16` | Yes (`37,867` test) | Yes (`37,953` test) | Yes (`34,416` test) | Primary health-indicator track |
| `C` | `L + H + D` | `21` | Yes (`37,867` test) | No (`C` defines primary) | Yes (`34,416` test) | Full combined benchmark |
| `B-S1` | `H_S1 + D` | `13` | Yes (`37,867` test) | Yes (`37,748` test) | — | Care-utilization sensitivity (`B`) |
| `C-S1` | `L + H_S1 + D` | `18` | Yes (`37,867` test) | Yes (`37,899` test) | — | Care-utilization sensitivity (`C`) |
| `B-S2` | `H_S2 + D` | `10` | Yes (`37,867` test) | Yes (`37,495` test) | — | Downstream-burden sensitivity (`B`) |
| `C-S2` | `L + H_S2 + D` | `15` | Yes (`37,867` test) | Yes (`37,996` test) | — | Downstream-burden sensitivity (`C`) |

---

## 7. Data Preprocessing and Split Methodology

### Preprocessing Factories (`src/data/preprocessing.py`)

Both preprocessing constructors return **unfitted** `sklearn.compose.ColumnTransformer` pipelines integrated directly inside `sklearn.pipeline.Pipeline([("preprocessor", ...), ("model", ...)])` so zero statistics leak from validation or test partitions:

- **Linear Preprocessing (`build_linear_preprocessor`, Logistic Regression):**
  - Binary (`14` cols max): `SimpleImputer(strategy="most_frequent")` numeric `{0, 1}` passthrough.
  - Ordinal (`GenHlth`, `Age`, `Education`, `Income`): `SimpleImputer(strategy="most_frequent")` followed by `OneHotEncoder(categories=ORDINAL_CATEGORIES, handle_unknown="ignore", sparse_output=False)` (`32` ordinal levels -> `49` total columns for `C` without extra day flags; `36` for `B`; `31` for `A`), avoiding false linear-interval assumptions across unequal brackets.
  - Numerical (`BMI`, `MentHlth`, `PhysHlth`): `SimpleImputer(strategy="median")` followed by `StandardScaler()`.
- **Tree Preprocessing (`build_tree_preprocessor`, Random Forest & XGBoost):**
  - Preserves `{0, 1}` binaries, native ordered integer codes (`1..K`), and unscaled `BMI`, `MentHlth`, and `PhysHlth` values with defensive `most_frequent` / `median` imputers (`21` columns in `C`).

### Dual-Control Deterministic Group-Aware Splitting (`src/data/splitting.py`)

Naive `70/15/15` row-level random splitting leaks `12.99%` of test rows (`4,943 / 38,052`) as exact 21-feature training matches (`12.14%` exact 22-column copies). At the same time, connected-component grouping across reduced experiments collapses into `99%–100%` giant components. Phase 2 therefore implemented the approved **Dual-Control Splitting Methodology** (`assign_group_stratified_split`, `RANDOM_SEED = 42`):

1. Group records by exact tuple equality on the grouping feature columns, computing group size $n$ and positive count $\text{pos}$.
2. Stratify each unique signature by `(label_type, size_bin)` where `label_type` distinguishes pure negative (`0`), pure positive (`1`), and mixed-label (`2`) groups, and `size_bin` bins group sizes over `(0, 1, 2, 5, 10, max+1]`.
3. Within each deterministically sorted stratum, permute group indices via `np.random.default_rng(42)` and assign modulo-20 buckets: `<14` $\to$ `train` (`70%`), `14–16` $\to$ `val` (`15%`), `17–19` $\to$ `test` (`15%`).

```mermaid
flowchart TD
    RAW["Raw UCI CSV (253,680 rows x 22 cols)<br/>SHA-256 Verified"] --> DUP["Exact (X,y) Deduplication<br/>(229,474 rows; 1,566 conflict pairs kept)"]
    RAW --> PRIM["Primary Benchmark Split (C: 21-feat grouped)<br/>Train 177,902 | Val 37,911 | Test 37,867 (13.97% pos)<br/>0 cross-split 21-feat overlap"]
    RAW --> SENS["6 Own-Signature Sensitivity Splits<br/>A, B, B-S1, C-S1, B-S2, C-S2<br/>0 cross-split reduced-feat overlap"]
    DUP --> DED["Dedup Sensitivity Split (dedup_c: 21-feat grouped)<br/>Train 160,642 | Val 34,416 | Test 34,416 (15.29% pos)<br/>0 cross-split 21-feat overlap"]
```
*Diagram 2: Dual-Control data-splitting pipeline isolating primary paired inference (`primary`), unseen-combination generalization (`sensitivity`), and profile multiplicity sensitivity (`dedup`).*

### Exact Split Sizes, Target Rates & Conceptual Distinctions

- **Full-Profile Duplicate Prevention vs. Reduced-Signature Overlap:** The common primary `C` split guarantees `0` shared 21-feature profiles across `train`/`val`/`test`, enabling valid paired tests on `n_test = 37,867`. However, when using fewer columns (`<21`), reduced signatures inevitably recur (`97.40%` test-row overlap in `A`, `26.35%` in `B`). The `6` separate own-signature splits test **generalization to unseen feature combinations** (`0` reduced-signature overlap), whereas `A0` (`32` cells) and `D0` (`1,128` cells) remain on the common primary split because coarse demographic/lifestyle overlaps reflect natural population frequencies rather than individual duplication. Neither split mode establishes or rules out **actual respondent-level leakage** in the absence of person identifiers.
- **Experiment `A` Tolerance Exception (`±0.75` pp / `±2.5%`):** In `mode="sensitivity"`, grouping Experiment `A` (`9` features) collapses `253,680` rows into `17,820` signatures (`7,971` mixed groups spanning `218,998` rows, up to `1,854` rows per group). A `50`-seed audit confirmed that only `9/50` seeds (`18%`) meet `±0.5` pp and `±1.0%` simultaneously; under fixed `seed = 42`, `A`'s `val` positivity (`13.3692%`, `-0.5641` pp) and split sizes (`68.24% / 16.26% / 15.50%`) outperform the `50`-seed median without cherry-picking seeds. All other splits satisfy `±0.5` pp and `±1.0%`.

| Split Track | Grouping Key | Total Rows | Unique Groups | Train Rows (Pos %) | Val Rows (Pos %) | Test Rows (Pos %) | Cross-Split Sig Overlap |
|---|---|---:|---:|---|---|---|---:|
| **`primary_c` (shared by 10 runs)** | `21` feats (`C`) | `253,680` | `227,908` | `177,902` (`13.9189%`) | `37,911` (`13.9616%`) | `37,867` (`13.9726%`) | `0` |
| **`dedup_c` (`A`, `B`, `C`)** | `21` feats (`C`) | `229,474` | `227,908` | `160,642` (`15.2967%`) | `34,416` (`15.2894%`) | `34,416` (`15.2894%`) | `0` |
| **`sens_A` (`L+D`)** | `9` feats (`A`) | `253,680` | `17,820` | `173,111` (`14.137%`) | `41,259` (`13.369%`) | `39,310` (`13.630%`) | `0` |
| **`sens_B` (`H+D`)** | `16` feats (`B`) | `253,680` | `193,706` | `177,917` (`13.917%`) | `37,810` (`13.965%`) | `37,953` (`13.978%`) | `0` |
| **`sens_B_S1`** | `13` feats | `253,680` | `186,804` | `178,092` (`13.915%`) | `37,840` (`13.943%`) | `37,748` (`14.009%`) | `0` |
| **`sens_C_S1`** | `18` feats | `253,680` | `225,055` | `177,855` (`13.927%`) | `37,926` (`13.940%`) | `37,899` (`13.956%`) | `0` |
| **`sens_B_S2`** | `10` feats | `253,680` | `118,303` | `177,724` (`13.959%`) | `38,461` (`13.705%`) | `37,495` (`14.047%`) | `0` |
| **`sens_C_S2`** | `15` feats | `253,680` | `189,041` | `177,359` (`13.964%`) | `38,325` (`13.774%`) | `37,996` (`13.951%`) | `0` |

---

## 8. Experimental Design

All three model families were trained on the exact same `load_experiment_splits` training partitions across all `19` runs per model (`57` total runs: `10` primary + `6` own-signature sensitivity + `3` dedup), without oversampling or SMOTE (`random_state = 42`):

### Pre-Specified Model Grids (`8` Configs per Family)

1. **Logistic Regression (`src/models/logistic_regression.py`):** Linear preprocessing (`build_linear_preprocessor`) + `LogisticRegression(solver="lbfgs", max_iter=1000, random_state=42)` across $C \in \{0.01, 0.1, 1.0, 10.0\} \times \text{class\_weight} \in \{\text{None}, \text{"balanced"}\}$.
2. **Random Forest (`src/models/random_forest.py`):** Tree preprocessing (`build_tree_preprocessor`) + `RandomForestClassifier(n_estimators=200, max_features="sqrt", random_state=42, n_jobs=-1)` across $\text{max\_depth} \in \{10, 16\} \times \text{min\_samples\_leaf} \in \{5, 20\} \times \text{class\_weight} \in \{\text{None}, \text{"balanced\_subsample"}\}$.
3. **XGBoost (`src/models/xgboost.py`):** Tree preprocessing (`build_tree_preprocessor`) + `XGBClassifier(n_estimators=300, subsample=0.8, colsample_bytree=0.8, eval_metric="aucpr", tree_method="hist", random_state=42, n_jobs=-1)` across $\text{max\_depth} \in \{3, 5\} \times \text{learning\_rate} \in \{0.05, 0.1\} \times \text{scale\_pos\_weight} \in \{1.0, n_{\text{neg,train}} / n_{\text{pos,train}}\}$ (`6.184476` on primary, `6.0738–6.1863` on sensitivity, `5.5373` on dedup).

### Selection, Thresholding & Test-Set Protection

- **Validation-Only Model Selection:** All `8` configurations were fitted solely on `(X_train, y_train)` and ranked strictly by **`val` PR-AUC** (deterministic tie-breakers: higher `val` ROC-AUC, lower `val` Brier score, lower complexity, unweighted before balanced, lexicographically largest `config_id`).
- **Frozen Operating Thresholds (`src/evaluation/thresholds.py`):** Over validation probabilities $\hat{p}_{\text{val}}$ and deterministic grid $\tau \in \{0.01, 0.02, \dots, 0.99\}$:
  - **$\tau^*_{\text{F1}}$:** Maximizes validation F1 (tie-break: higher Recall, then larger $\tau$). Targets precision–recall harmonic balance.
  - **$\tau^*_{\text{screen}}$:** Maximizes validation Specificity over $\{\tau : \text{Recall}_{\text{val}}(\tau) \ge 0.75\}$ (tie-break: higher Recall, then larger $\tau$; infeasible fallback recorded as `feasible_recall_target = false`). Targets high case-capture screening sensitivity (`>= 75%` validation recall). All `57/57` runs achieved `feasible_recall_target = True`.
- **Test Isolation:** Neither test features nor test labels influenced preprocessing, `scale_pos_weight`, hyperparameter choice, or $\tau^*$. Test evaluation was performed once per run and persisted at full float precision (`test_predictions.csv`).

---

## 9. Evaluation Metrics

Let $y_i \in \{0, 1\}$ denote `Diabetes_binary` and $\hat{p}_i \in [0, 1]$ the predicted probability of `Diabetes_binary = 1`.

1. **PR-AUC (Average Precision, Primary Metric):**
   $$\text{AP} = \sum_{k} (R_k - R_{k-1}) P_k$$
   where $(P_k, R_k)$ are precision and recall across sorted score thresholds. Unlike accuracy (which assigns `86.07%` to a trivial all-zero classifier) and ROC-AUC (whose false-positive denominator is diluted by `32,576` negatives), PR-AUC directly evaluates positive predictive concentration above the base prevalence (`0.1397` on primary test; `0.1529` on dedup test).
2. **ROC-AUC:** Area under $\text{TPR}(\tau)$ vs. $\text{FPR}(\tau)$, measuring rank separation between positives and negatives across all cutoffs.
3. **Thresholded Classification Metrics (at $\tau^*_{\text{F1}}$ and $\tau^*_{\text{screen}}$, predicting $\hat{y}_i = \mathbb{I}[\hat{p}_i \ge \tau^*]$):**
   - $\text{Precision} = \frac{\text{TP}}{\text{TP}+\text{FP}}$, $\quad \text{Recall (Sensitivity)} = \frac{\text{TP}}{\text{TP}+\text{FN}}$, $\quad \text{Specificity} = \frac{\text{TN}}{\text{TN}+\text{FP}}$,
   - $\text{F1} = \frac{2 \cdot \text{Precision} \cdot \text{Recall}}{\text{Precision}+\text{Recall}}$, $\quad \text{Balanced Accuracy} = \frac{\text{Recall} + \text{Specificity}}{2}$.
4. **Probability Calibration & Proper Scoring Metrics (`src/evaluation/calibration.py`):**
   - **Brier Score & Brier Skill Score (BSS):** $\text{BS} = \frac{1}{N}\sum_{i=1}^N (\hat{p}_i - y_i)^2$, $\quad \text{BSS} = 1 - \frac{\text{BS}}{\bar{y}(1 - \bar{y})}$ (climatology reference `0.120203` primary; `0.129517` dedup; $\text{BSS} < 0$ denotes worse probabilistic error than constant base-rate prediction).
   - **Log Loss:** $-\frac{1}{N}\sum [y_i \ln(\tilde{p}_i) + (1-y_i)\ln(1-\tilde{p}_i)]$ with clipping at $10^{-12}$.
   - **Logistic Calibration Intercept & Slope:** Unregularized logistic fit $\text{logit}\, P(y_i=1) = \alpha + \beta \,\text{logit}(\tilde{p}_i)$, where $(\alpha, \beta) = (0, 1)$ is ideal, alongside intercept-at-slope-1 ($\alpha \mid \beta=1$).
   - **Expected Calibration Error (ECE-10) & MCE-10:** $\text{ECE} = \sum_{b=1}^{10} \frac{n_b}{N} |\bar{y}_b - \bar{p}_b|$ and $\text{MCE} = \max_b |\bar{y}_b - \bar{p}_b|$, evaluated over both uniform-width bins and equal-frequency quantile bins.

---

## 10. Model Performance Results

### 10.1 Validation-Only Model Selection Summary (`Primary Split`, `n_val = 37,911`)

Selecting strictly by validation PR-AUC before inspecting `test` favored **XGBoost in `9 / 10` primary experiments** (`D0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2`), while Logistic Regression led marginally on 5-feature `A0` (`0.1951` vs. `0.1945`):

| Exp | Logistic Regression (Selected Config \| Val PR / ROC / Brier) | Random Forest (Selected Config \| Val PR / ROC / Brier) | XGBoost (Selected Config \| Val PR / ROC / Brier) | Val-Selected Family |
|---|---|---|---|---|
| `D0` | `lr_c0.01_unweighted` \| `0.2556 / 0.7098 / 0.1125` | `rf_d10_leaf20_balanced_sub` \| `0.2562 / 0.7104 / 0.2199` | `xgb_d3_lr0.05_balanced` \| **`0.2610`** `/ 0.7137 / 0.2213` | XGBoost |
| `A0` | `lr_c0.01_unweighted` \| **`0.1951`** `/ 0.6211 / 0.1175` | `rf_d10_leaf20_balanced_sub` \| `0.1945 / 0.6202 / 0.2394` | `xgb_d5_lr0.1_balanced` \| `0.1945 / 0.6203 / 0.2394` | Logistic Reg. |
| `B0` | `lr_c1.0_unweighted` \| `0.3983 / 0.8127 / 0.1000` | `rf_d10_leaf5_unweighted` \| `0.4146 / 0.8177 / 0.0988` | `xgb_d3_lr0.1_unweighted` \| **`0.4170`** `/ 0.8188 / 0.0985` | XGBoost |
| `A` | `lr_c1.0_unweighted` \| `0.2686 / 0.7235 / 0.1114` | `rf_d10_leaf5_unweighted` \| `0.2760 / 0.7274 / 0.1108` | `xgb_d3_lr0.1_balanced` \| **`0.2771`** `/ 0.7286 / 0.2166` | XGBoost |
| `B` | `lr_c10.0_unweighted` \| `0.4115 / 0.8255 / 0.0983` | `rf_d16_leaf20_unweighted` \| `0.4280 / 0.8283 / 0.0972` | `xgb_d3_lr0.1_unweighted` \| **`0.4334`** `/ 0.8311 / 0.0966` | XGBoost |
| **`C`** | `lr_c0.1_unweighted` \| `0.4155 / 0.8271 / 0.0979` | `rf_d16_leaf20_unweighted` \| `0.4313 / 0.8297 / 0.0970` | `xgb_d5_lr0.05_unweighted` \| **`0.4381`** `/ 0.8328 / 0.0962` | **XGBoost** |
| `B-S1` | `lr_c0.1_unweighted` \| `0.4100 / 0.8245 / 0.0984` | `rf_d16_leaf20_unweighted` \| `0.4271 / 0.8275 / 0.0973` | `xgb_d3_lr0.1_unweighted` \| **`0.4320`** `/ 0.8298 / 0.0968` | XGBoost |
| `C-S1` | `lr_c0.1_unweighted` \| `0.4140 / 0.8260 / 0.0981` | `rf_d16_leaf20_unweighted` \| `0.4297 / 0.8290 / 0.0971` | `xgb_d3_lr0.1_unweighted` \| **`0.4367`** `/ 0.8315 / 0.0965` | XGBoost |
| `B-S2` | `lr_c10.0_unweighted` \| `0.3776 / 0.8025 / 0.1020` | `rf_d10_leaf20_unweighted` \| `0.3928 / 0.8063 / 0.1007` | `xgb_d3_lr0.05_unweighted` \| **`0.3997`** `/ 0.8091 / 0.1001` | XGBoost |
| `C-S2` | `lr_c10.0_unweighted` \| `0.3833 / 0.8053 / 0.1015` | `rf_d16_leaf20_unweighted` \| `0.3982 / 0.8088 / 0.1003` | `xgb_d3_lr0.1_balanced` \| **`0.4050`** `/ 0.8122 / 0.1835` | XGBoost |

### 10.2 Primary Benchmark Test Performance (`mode="primary"`, `n_test = 37,867`, `13.9726%` Pos)

All `30` primary runs share identical test rows (`32,576` class `0`, `5,291` class `1`; random-guessing PR-AUC baseline = `0.1397`):

| Exp | Model | Test PR-AUC [95% CI] | Test ROC-AUC [95% CI] | Test Brier | $\tau^*_{\text{F1}}$ | F1 ($\tau^*_{\text{F1}}$) | $\tau^*_{\text{screen}}$ | Prec ($\tau^*_{\text{scr}}$) | Recall ($\tau^*_{\text{scr}}$) | Spec ($\tau^*_{\text{scr}}$) | Bal Acc ($\tau^*_{\text{scr}}$) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `D0` | LR | `0.2486 [0.2419, 0.2572]` | `0.7006 [0.6939, 0.7076]` | `0.1132` | `0.16` | `0.3331` | `0.13` | `0.2121` | `0.7356` | `0.5563` | `0.6459` |
| `D0` | RF | `0.2531 [0.2460, 0.2623]` | `0.7022 [0.6954, 0.7092]` | `0.2202` | `0.56` | `0.3347` | `0.49` | `0.2137` | `0.7471` | `0.5534` | `0.6503` |
| `D0` | XGB | `0.2551 [0.2478, 0.2642]` | `0.7045 [0.6978, 0.7114]` | `0.2219` | `0.55` | `0.3384` | `0.49` | `0.2148` | `0.7430` | `0.5589` | `0.6509` |
| `A0` | LR | `0.1914 [0.1861, 0.1969]` | `0.6187 [0.6108, 0.6267]` | `0.1177` | `0.14` | `0.2860` | `0.10` | `0.1436` | `0.9820` | `0.0487` | `0.5154` |
| `A0` | RF | `0.1931 [0.1877, 0.1987]` | `0.6185 [0.6103, 0.6267]` | `0.2397` | `0.53` | `0.2856` | `0.44` | `0.1653` | `0.8055` | `0.3395` | `0.5725` |
| `A0` | XGB | `0.1931 [0.1877, 0.1987]` | `0.6183 [0.6103, 0.6266]` | `0.2398` | `0.53` | `0.2856` | `0.44` | `0.1654` | `0.8053` | `0.3400` | `0.5727` |
| `B0` | LR | `0.4037 [0.3918, 0.4165]` | `0.8135 [0.8072, 0.8190]` | `0.0997` | `0.20` | `0.4504` | `0.14` | `0.3037` | `0.7507` | `0.7205` | `0.7356` |
| `B0` | RF | `0.4222 [0.4102, 0.4337]` | `0.8191 [0.8128, 0.8245]` | `0.0985` | `0.24` | `0.4564` | `0.15` | `0.3066` | `0.7617` | `0.7202` | `0.7409` |
| `B0` | XGB | `0.4225 [0.4106, 0.4342]` | `0.8195 [0.8135, 0.8248]` | `0.0983` | `0.25` | `0.4559` | `0.15` | `0.3082` | `0.7600` | `0.7230` | `0.7415` |
| `A` | LR | `0.2623 [0.2549, 0.2707]` | `0.7141 [0.7074, 0.7210]` | `0.1122` | `0.17` | `0.3468` | `0.13` | `0.2209` | `0.7386` | `0.5769` | `0.6577` |
| `A` | RF | `0.2665 [0.2586, 0.2757]` | `0.7175 [0.7107, 0.7245]` | `0.1117` | `0.18` | `0.3502` | `0.13` | `0.2189` | `0.7566` | `0.5615` | `0.6591` |
| `A` | XGB | `0.2690 [0.2614, 0.2784]` | `0.7192 [0.7123, 0.7260]` | `0.2177` | `0.57` | `0.3525` | `0.49` | `0.2242` | `0.7396` | `0.5844` | `0.6620` |
| `B` | LR | `0.4131 [0.4019, 0.4266]` | `0.8234 [0.8178, 0.8285]` | `0.0985` | `0.21` | `0.4628` | `0.15` | `0.3168` | `0.7509` | `0.7369` | `0.7439` |
| `B` | RF | `0.4332 [0.4212, 0.4454]` | `0.8278 [0.8222, 0.8332]` | `0.0972` | `0.24` | `0.4690` | `0.16` | `0.3170` | `0.7583` | `0.7347` | `0.7465` |
| `B` | XGB | `0.4346 [0.4221, 0.4469]` | `0.8297 [0.8242, 0.8349]` | `0.0969` | `0.24` | `0.4721` | `0.16` | `0.3216` | `0.7501` | `0.7430` | `0.7466` |
| `C` | LR | `0.4159 [0.4046, 0.4297]` | `0.8248 [0.8193, 0.8301]` | `0.0983` | `0.21` | `0.4633` | `0.15` | `0.3173` | `0.7507` | `0.7376` | `0.7442` |
| `C` | RF | `0.4359 [0.4236, 0.4481]` | `0.8293 [0.8236, 0.8346]` | `0.0970` | `0.23` | **`0.4729`** | `0.17` | **`0.3246`** | `0.7411` | **`0.7496`** | `0.7453` |
| **`C`** | **XGB** | **`0.4383 [0.4263, 0.4503]`** | **`0.8311 [0.8257, 0.8364]`** | **`0.0966`** | `0.23` | `0.4702` | `0.16` | `0.3244` | `0.7501` | `0.7463` | **`0.7482`** |
| `B-S1` | LR | `0.4113 [0.4003, 0.4246]` | `0.8219 [0.8163, 0.8269]` | `0.0987` | `0.21` | `0.4611` | `0.15` | `0.3166` | `0.7483` | `0.7377` | `0.7430` |
| `B-S1` | RF | `0.4312 [0.4194, 0.4435]` | `0.8266 [0.8209, 0.8320]` | `0.0973` | `0.23` | `0.4682` | `0.16` | `0.3160` | `0.7560` | `0.7342` | `0.7451` |
| `B-S1` | XGB | `0.4323 [0.4201, 0.4450]` | `0.8280 [0.8226, 0.8333]` | `0.0971` | `0.24` | `0.4704` | `0.16` | `0.3210` | `0.7475` | `0.7432` | `0.7454` |
| `C-S1` | LR | `0.4140 [0.4027, 0.4276]` | `0.8232 [0.8175, 0.8283]` | `0.0985` | `0.21` | `0.4620` | `0.15` | `0.3172` | `0.7479` | `0.7385` | `0.7432` |
| `C-S1` | RF | `0.4350 [0.4226, 0.4475]` | `0.8280 [0.8222, 0.8334]` | `0.0971` | `0.24` | `0.4693` | `0.17` | `0.3258` | `0.7399` | `0.7514` | `0.7456` |
| `C-S1` | XGB | `0.4351 [0.4230, 0.4477]` | `0.8293 [0.8239, 0.8347]` | `0.0968` | `0.23` | `0.4713` | `0.16` | `0.3230` | `0.7452` | `0.7463` | `0.7458` |
| `B-S2` | LR | `0.3833 [0.3723, 0.3954]` | `0.8030 [0.7968, 0.8091]` | `0.1016` | `0.20` | `0.4388` | `0.14` | `0.2905` | `0.7535` | `0.7011` | `0.7273` |
| `B-S2` | RF | `0.4002 [0.3885, 0.4114]` | `0.8081 [0.8024, 0.8139]` | `0.1003` | `0.21` | `0.4461` | `0.15` | `0.2942` | `0.7569` | `0.7051` | `0.7310` |
| `B-S2` | XGB | `0.4013 [0.3892, 0.4128]` | `0.8088 [0.8027, 0.8145]` | `0.1001` | `0.21` | `0.4494` | `0.15` | `0.3006` | `0.7420` | `0.7196` | `0.7308` |
| `C-S2` | LR | `0.3870 [0.3757, 0.3991]` | `0.8053 [0.7991, 0.8114]` | `0.1012` | `0.19` | `0.4414` | `0.14` | `0.2924` | `0.7528` | `0.7041` | `0.7284` |
| `C-S2` | RF | `0.4036 [0.3924, 0.4148]` | `0.8096 [0.8034, 0.8152]` | `0.1001` | `0.21` | `0.4495` | `0.15` | `0.2924` | `0.7579` | `0.7021` | `0.7300` |
| `C-S2` | XGB | `0.4054 [0.3938, 0.4165]` | `0.8112 [0.8051, 0.8170]` | `0.1827` | `0.61` | `0.4502` | `0.53` | `0.3053` | `0.7403` | `0.7264` | `0.7334` |

*(At default cutoff `0.50`, unweighted `Primary C` models miss `83.6%–88.7%` of cases [`Recall`: `0.1537` LR, `0.1134` RF, `0.1642` XGB], proving validation-tuned thresholds are mandatory.)*

![Figure 1: Primary PR-AUC Comparison](../artifacts/phase3/model_comparison/figures/fig1_primary_pr_auc_comparison.png)  
*Figure 1 — Primary Benchmark PR-AUC Comparison (`n_test = 37,867`; x-axis: Experiment ID, y-axis: Test PR-AUC with 95% stratified bootstrap CIs). Source: `python -m src.evaluation.model_comparison` (`fig1_primary_pr_auc_comparison.png`).*

![Figure 2: Primary ROC-AUC Comparison](../artifacts/phase3/model_comparison/figures/fig2_primary_roc_auc_comparison.png)  
*Figure 2 — Primary Benchmark ROC-AUC Comparison (`n_test = 37,867`; x-axis: Experiment ID, y-axis: Test ROC-AUC with 95% CIs). Source: `python -m src.evaluation.model_comparison` (`fig2_primary_roc_auc_comparison.png`).*

![Figure 3: Screening Operating Point Performance](../artifacts/phase3/model_comparison/figures/fig5_screening_recall_specificity.png)  
*Figure 3 — Screening Performance at Frozen $\tau^*_{\text{screen}}$ (Recall vs. Specificity on `mode="primary"`). Note that a subset of models sit slightly below `0.75` test recall (e.g., `RF C`: `0.7411`, `XGB C-S2`: `0.7403`) due to normal validation-to-test sampling variance because $\tau^*_{\text{screen}}$ was locked strictly on `val`. Source: `python -m src.evaluation.model_comparison` (`fig5_screening_recall_specificity.png`).*

### 10.3 Secondary Generalization Tracks (Own-Signature Sensitivity & Deduplicated `dedup_c`)

- **Own-Signature Sensitivity (`mode="sensitivity"`, Descriptive):** Across unseen feature combinations (`0` reduced-signature overlap, distinct test populations `37,495–39,310`), PR-AUC tracks preserve exact substantive ordering: `B` (`LR 0.4250`, `RF 0.4455`, `XGB 0.4454`), `C-S1` (`0.4155 / 0.4379 / 0.4413`), and `C-S2` (`0.3819 / 0.3965 / 0.4009`) consistently outpace `A` (`0.2685 / 0.2763 / 0.2757`).
- **Exact `(X, y)` Deduplication (`mode="dedup"`, `n_test = 34,416`, `15.2894%` Pos):** Removing `24,206` repeated full profiles increases baseline prevalence to `0.1529`, yet `C > B > A` holds uniformly (`LR`: `0.4179 > 0.4136 > 0.2769`; `RF`: `0.4356 > 0.4305 > 0.2813`; `XGB`: `0.4392 > 0.4358 > 0.2843`).

![Figure 4: Ablation and Sensitivity Summary](../artifacts/phase3/model_comparison/figures/fig4_feature_group_ablation_and_sensitivity.png)  
*Figure 4 — Feature-Group Ablation (`D0`, `A0`, `B0`, `A`, `B`, `C`), Healthcare/Downstream Sensitivity (`S1`, `S2`), Own-Signature Sensitivity, and Deduplicated (`dedup_c`) PR-AUC Generalization. Source: `python -m src.evaluation.model_comparison` (`fig4_feature_group_ablation_and_sensitivity.png`).*

---

## 11. Statistical Comparison

Formal inference in `src/evaluation/model_comparison.py` respects strict test-set identity rules from Section 9 of `reports/phase3_modeling_protocol.md`: paired tests run **only** on identical `row_id` sets (`primary_c` `n = 37,867`, `32,576` negatives + `5,291` positives; or within `dedup_c` `n = 34,416`), using identical stratified bootstrap indices (`B = 1,000`, `seed = 42`) and Holm–Bonferroni FWER adjustment.

### 11.1 Primary Confirmatory Paired Bootstrap (`m = 24` Family)

PR-AUC (`19 / 24` Holm-significant at $\alpha = 0.05$) and ROC-AUC (`24 / 24` Holm-significant) are controlled in separate $m = 24$ families (`15` feature-group contrasts + `9` model-family contrasts):

| # | Family | Comparison | $\Delta\text{PR-AUC}$ [95% CI] | PR $p_{\text{raw}}$ | PR $p_{\text{Holm}}$ ($m=24$) | PR Sig | $\Delta\text{ROC-AUC}$ [95% CI] | ROC $p_{\text{Holm}}$ | ROC Sig |
|---:|---|---|---|---:|---:|:---:|---|---:|:---:|
| 1 | Feature | `LR: C vs B` | `+0.0028 [+0.0014, +0.0044]` | `0.0010` | `0.0240` | Yes | `+0.0014 [+0.0007, +0.0022]` | `0.0240` | Yes |
| 2 | Feature | `RF: C vs B` | `+0.0027 [+0.0005, +0.0049]` | `0.0200` | `0.1000` | **No** | `+0.0015 [+0.0008, +0.0022]` | `0.0240` | Yes |
| 3 | Feature | `XGB: C vs B` | `+0.0038 [+0.0012, +0.0064]` | `0.0060` | `0.0360` | Yes | `+0.0014 [+0.0005, +0.0023]` | `0.0240` | Yes |
| 4 | Feature | `LR: C vs A` | `+0.1536 [+0.1423, +0.1654]` | `0.0010` | `0.0240` | Yes | `+0.1108 [+0.1043, +0.1167]` | `0.0240` | Yes |
| 5 | Feature | `RF: C vs A` | `+0.1694 [+0.1571, +0.1807]` | `0.0010` | `0.0240` | Yes | `+0.1118 [+0.1053, +0.1178]` | `0.0240` | Yes |
| 6 | Feature | `XGB: C vs A` | `+0.1693 [+0.1566, +0.1809]` | `0.0010` | `0.0240` | Yes | `+0.1119 [+0.1055, +0.1178]` | `0.0240` | Yes |
| 7 | Feature | `LR: B vs A` | `+0.1507 [+0.1392, +0.1623]` | `0.0010` | `0.0240` | Yes | `+0.1094 [+0.1025, +0.1155]` | `0.0240` | Yes |
| 8 | Feature | `RF: B vs A` | `+0.1667 [+0.1543, +0.1781]` | `0.0010` | `0.0240` | Yes | `+0.1103 [+0.1035, +0.1166]` | `0.0240` | Yes |
| 9 | Feature | `XGB: B vs A` | `+0.1656 [+0.1531, +0.1773]` | `0.0010` | `0.0240` | Yes | `+0.1105 [+0.1040, +0.1166]` | `0.0240` | Yes |
| 10 | Feature | `LR: A vs D0` | `+0.0137 [+0.0098, +0.0179]` | `0.0010` | `0.0240` | Yes | `+0.0134 [+0.0108, +0.0160]` | `0.0240` | Yes |
| 11 | Feature | `RF: A vs D0` | `+0.0133 [+0.0083, +0.0185]` | `0.0010` | `0.0240` | Yes | `+0.0153 [+0.0121, +0.0187]` | `0.0240` | Yes |
| 12 | Feature | `XGB: A vs D0` | `+0.0140 [+0.0095, +0.0186]` | `0.0010` | `0.0240` | Yes | `+0.0147 [+0.0117, +0.0177]` | `0.0240` | Yes |
| 13 | Feature | `LR: B vs D0` | `+0.1645 [+0.1530, +0.1768]` | `0.0010` | `0.0240` | Yes | `+0.1228 [+0.1162, +0.1291]` | `0.0240` | Yes |
| 14 | Feature | `RF: B vs D0` | `+0.1800 [+0.1668, +0.1925]` | `0.0010` | `0.0240` | Yes | `+0.1256 [+0.1189, +0.1320]` | `0.0240` | Yes |
| 15 | Feature | `XGB: B vs D0` | `+0.1795 [+0.1671, +0.1918]` | `0.0010` | `0.0240` | Yes | `+0.1252 [+0.1187, +0.1313]` | `0.0240` | Yes |
| 16 | Model | `A: RF vs LR` | `+0.0042 [-0.0001, +0.0082]` | `0.0580` | `0.2160` | **No** | `+0.0035 [+0.0015, +0.0056]` | `0.0240` | Yes |
| 17 | Model | `B: RF vs LR` | `+0.0201 [+0.0132, +0.0261]` | `0.0010` | `0.0240` | Yes | `+0.0044 [+0.0025, +0.0063]` | `0.0240` | Yes |
| 18 | Model | `C: RF vs LR` | `+0.0200 [+0.0135, +0.0256]` | `0.0010` | `0.0240` | Yes | `+0.0045 [+0.0027, +0.0063]` | `0.0240` | Yes |
| 19 | Model | `A: XGB vs LR` | `+0.0067 [+0.0026, +0.0108]` | `0.0040` | `0.0280` | Yes | `+0.0051 [+0.0033, +0.0069]` | `0.0240` | Yes |
| 20 | Model | `B: XGB vs LR` | `+0.0215 [+0.0150, +0.0272]` | `0.0010` | `0.0240` | Yes | `+0.0063 [+0.0046, +0.0080]` | `0.0240` | Yes |
| 21 | Model | `C: XGB vs LR` | `+0.0224 [+0.0155, +0.0284]` | `0.0010` | `0.0240` | Yes | `+0.0062 [+0.0045, +0.0080]` | `0.0240` | Yes |
| 22 | Model | `A: XGB vs RF` | `+0.0026 [-0.0001, +0.0050]` | `0.0540` | `0.2160` | **No** | `+0.0017 [+0.0004, +0.0029]` | `0.0240` | Yes |
| 23 | Model | `B: XGB vs RF` | `+0.0014 [-0.0020, +0.0049]` | `0.4540` | `0.4540` | **No** | `+0.0019 [+0.0006, +0.0031]` | `0.0240` | Yes |
| 24 | Model | `C: XGB vs RF` | `+0.0024 [-0.0014, +0.0060]` | `0.1760` | `0.3520` | **No** | `+0.0018 [+0.0005, +0.0030]` | `0.0240` | Yes |

![Figure 5: Paired Bootstrap Differences](../artifacts/phase3/model_comparison/figures/fig3_paired_bootstrap_differences.png)  
*Figure 5 — Paired Bootstrap Contrasts Across All 24 Confirmatory Hypotheses ($\Delta\text{PR-AUC}$ and $\Delta\text{ROC-AUC}$ with 95% CIs and Holm-adjusted significance indicators). Source: `python -m src.evaluation.model_comparison` (`fig3_paired_bootstrap_differences.png`).*

### 11.2 Paired McNemar Tests ($m = 24$ Within Policy, $m = 48$ Combined)

All `48` McNemar contrasts had $\text{total discordant} \ge 258$ (`>= 25`) and used continuity-corrected $\chi^2_{\text{cc}}$ at each model's independently frozen validation cutoff (`19/24` significant at $\tau^*_{\text{F1}}$, `21/24` at $\tau^*_{\text{screen}}$, `40/48` combined). Because `18` extreme contrasts (`C vs. A`, `B vs. A`, `B vs. D0` across LR/RF/XGB at both policies, $\chi^2_{\text{cc}} \in [1559.49, 3343.48]$) underflowed IEEE 754 `float64` (`< 2.225e-308`) and serialized as `0.0` in `primary_mcnemar_m24_m48.csv`, we recomputed their exact two-sided probabilities in log space via `scipy.special.log_ndtr(-sqrt(chi2_cc)) + ln(2)` and applied the exact Holm multipliers:

| Comparison | Policy | `n10` | `n01` | $\chi^2_{\text{cc}}$ | Exact $p_{\text{raw}}$ | Exact $p_{\text{Holm}}$ (`m=24`) | Exact $p_{\text{Holm}}$ (`m=48`) |
|---|---|---:|---:|---:|---:|---:|---:|
| `LR: C vs B` | `tau_f1` / `tau_scr` | `291` / `347` | `279` / `325` | `0.21` / `0.66` | `0.6450` / `0.4179` | `1.0000` / `0.8358` | `1.0000` / `1.0000` (NS) |
| `RF: C vs B` | `tau_f1` / `tau_scr` | `396` / `719` | `602` / `324` | `42.11` / `148.84` | `8.63e-11` / `3.11e-34` | `6.04e-10` / `4.05e-33` | `1.38e-09` / `7.47e-33` |
| `XGB: C vs B` | `tau_f1` / `tau_scr` | `425` / `590` | `672` / `484` | `55.16` / `10.27` | `1.11e-13` / `1.36e-03` | `8.87e-13` / `5.42e-03` | `1.99e-12` / `0.0122` |
| `C vs A` (LR / RF / XGB) | `tau_f1` | — | — | `1612.88`–`1959.29` | `6.33e-428`–`1.16e-352` | `1.27e-426`–`1.98e-351` | `2.21e-426`–`3.72e-351` |
| `C vs A` (LR / RF / XGB) | `tau_screen` | — | — | `2786.43`–`3341.49` | `3.51e-728`–`1.30e-607` | `8.06e-727`–`2.34e-606` | `1.65e-726`–`5.33e-606` |
| `B vs A` (LR / RF / XGB) | `tau_f1` / `tau_scr` | — | — | `1559.49`–`2918.60` | `2.53e-636`–`4.63e-341` | `5.07e-635`–`7.41e-340` | `1.09e-634`–`1.44e-339` |
| `B vs D0` (LR / RF / XGB) | `tau_f1` / `tau_scr` | — | — | `2316.18`–`3343.48` | `1.30e-728`–`1.85e-505` | `3.11e-727`–`4.08e-504` | `6.23e-727`–`6.86e-504` |
| `C: RF vs LR` | `tau_f1` / `tau_scr` | `1202` / `1359` | `812` / `1021` | `75.13` / `47.72` | `4.40e-18` / `4.92e-12` | `4.40e-17` / `4.92e-11` | `9.23e-17` / `8.37e-11` |
| `C: XGB vs LR` | `tau_f1` / `tau_scr` | `1155` / `1230` | `797` / `952` | `65.29` / `35.16` | `6.46e-16` / `3.03e-09` | `5.81e-15` / `2.73e-08` | `1.23e-14` / `4.54e-08` |
| `C: XGB vs RF` | `tau_f1` / `tau_scr` | `638` / `793` | `670` / `853` | `0.73` / `2.11` | `0.3914` / `0.1459` | `1.0000` / `0.4376` | `1.0000` / `1.0000` (NS) |

### 11.3 Secondary Paired Sensitivity ($m_3 = 18$) & Dedup Exploratory ($m_{\text{dedup}} = 9$)

- **Secondary Paired Sensitivity (`mode="primary"`, `m_3 = 18`, `13/18` PR-AUC and `18/18` ROC-AUC Holm-significant):**
  - Excluding healthcare-access flags (`S1`) creates minor drops (`C vs C-S1`: LR `+0.0019` [`p_holm = 0.036`], RF `+0.0009` [`p_holm = 0.300` NS], XGB `+0.0032` [`p_holm = 0.048`]), and `C-S1 > B-S1` holds (`+0.0026` to `+0.0038` PR-AUC; significant in LR and RF, `0.064` NS in XGB).
  - Excluding downstream functional/general health (`S2`) triggers substantial, consistent Holm-significant drops (`C vs C-S2`: `+0.0289` to `+0.0329` PR-AUC; `B vs B-S2`: `+0.0298` to `+0.0333` PR-AUC; all `6` contrasts `p_holm = 0.0180`), yet `C-S2 > B-S2` still holds numerically across all `3` families (`+0.0035` to `+0.0041`, Holm-significant in LR and XGB).
- **Deduplicated Within-`dedup_c` Exploratory Contrasts (`m_dedup = 9`):** All `9/9` PR-AUC and `9/9` ROC-AUC contrasts are Holm-significant (`p_holm = 0.0090`), confirming `C > B` (`+0.0033` XGB, `+0.0051` RF, `+0.0043` LR) even after exact `(X, y)` duplicate removal.

---

## 12. Explainability Analysis (SHAP)

Model attribution was evaluated in `src/evaluation/explainability.py` (`SHAP 0.51.0`, seed `42`, background `n = 100` stratified from `primary/train.csv`, explanation samples `n = 1,000` for XGB/LR and `n = 250` for RF stratified from `primary/test.csv`) across `13` validation-selected models (`XGB`: `A, B, C, B-S1, C-S1, B-S2, C-S2`; `RF`: `A, B, C`; `LR`: `A, B, C`). Exact explainers matched each model family: `TreeExplainer(interventional, model_output="raw")` (log-odds) for XGBoost, `TreeExplainer(interventional, model_output="probability")` (class-1 probability) for Random Forest, and `LinearExplainer(maskers.Independent)` (log-odds `decision_function`) for Logistic Regression, summing transformed one-hot indicators cleanly per parent research variable. Exact SHAP additivity (`base_value + sum(parent_shap) ≈ model_output`) held to `<= 5.48e-6` (XGB), `<= 1.67e-8` (RF), and `<= 1.78e-15` (LR).

### Global Attribution Consensus (`Primary C`) & Domain Group Shifts

Across all three architectures on `Primary C`, the **top five features are identical in membership** (`GenHlth`, `Age`, `BMI`, `HighBP`, `HighChol`), accounting for `~70%–73%` of total `mean(|SHAP|)`:

| Model Family (Scale) | Top 5 Parent Features (Mean `\|SHAP\|` & Share %) | `L` (5 feats) Share % | `H` Share % | `D` (4 feats) Share % |
|---|---|---|---|---|
| **XGBoost `C`** (log-odds) | `GenHlth` (`0.5626`, `19.8%`), `Age` (`0.4185`, `14.7%`), `BMI` (`0.3993`, `14.0%`), `HighBP` (`0.3506`, `12.3%`), `HighChol` (`0.2874`, `10.1%`) | **`5.04%`** | **`67.77%`** | `27.19%` |
| **Random Forest `C`** (prob.) | `GenHlth` (`0.0397`, `18.3%`), `BMI` (`0.0359`, `16.6%`), `HighBP` (`0.0353`, `16.3%`), `HighChol` (`0.0251`, `11.6%`), `Age` (`0.0243`, `11.2%`) | **`4.18%`** | **`75.01%`** | `20.82%` |
| **Logistic Reg. `C`** (log-odds) | `GenHlth` (`0.5611`, `22.3%`), `Age` (`0.4099`, `16.3%`), `HighBP` (`0.3457`, `13.7%`), `BMI` (`0.2690`, `10.7%`), `HighChol` (`0.2626`, `10.4%`) | **`6.68%`** | **`65.25%`** | `28.07%` |
| **XGBoost `A`** (`L+D`, log-odds) | `Age` (`36.6%`), `Income` (`20.1%`), `PhysActivity` (`11.3%`), `Sex` (`8.9%`), `Education` (`7.9%`) | **`26.55%`** | — | `73.45%` |
| **XGBoost `C-S2`** (log-odds) | `BMI` (`18.8%`), `Age` (`17.4%`), `HighBP` (`16.1%`), `HighChol` (`13.6%`), `Income` (`9.6%`) | **`9.78%`** | **`55.11%`** | `35.11%` |

*Key insight:* Health indicators (`H`) dominate `Primary C` because proximal cardiometabolic and perceived health variables (`GenHlth`, `BMI`, `HighBP`, `HighChol`) capture shared variance with behaviors (`PhysActivity` vs. `GenHlth` $\rho = -0.2577$, `PhysActivity` vs. `DiffWalk` $\rho = -0.2540$). Consequently, `L`'s share drops from `26.55%` in `XGB A` to `5.04%` in `XGB C`, then nearly doubles to `9.78%` in `XGB C-S2` once `GenHlth`, `DiffWalk`, and `PhysHlth` are removed—mechanistically explaining why `C - B` adds only `+0.0038` PR-AUC while `C-S2 - B-S2` gains `+0.0041`. Notice also that `HvyAlcoholConsump` carries an inverse SHAP slope ($\rho = -0.3880$ in `XGB C`), illustrating reverse-causality/survey reporting patterns rather than clinical protection.

![Figure 6: XGBoost Primary C SHAP Beeswarm](../artifacts/phase3/explainability/figures/exp_fig1_xgb_c_beeswarm.png)  
*Figure 6 — Global SHAP Beeswarm Summary for `XGBoost Primary C` ($n = 1,000$ stratified test observations; x-axis: log-odds SHAP impact, y-axis: 21 predictors ranked by `mean(|SHAP|)`). Source: `python -m src.evaluation.explainability` (`exp_fig1_xgb_c_beeswarm.png`).*

![Figure 7: Normalized Global Importance Across Models](../artifacts/phase3/explainability/figures/exp_fig2_global_importance_bars.png)  
*Figure 7 — Normalized Global Feature Attribution Share (`%`) of Top 15 Predictors Across `XGBoost`, `Random Forest`, and `Logistic Regression` on `Primary C`. Comparing shares rather than raw magnitudes avoids mixing log-odds and probability scales. Source: `python -m src.evaluation.explainability` (`exp_fig2_global_importance_bars.png`).*

![Figure 8: Feature-Group SHAP Shares](../artifacts/phase3/explainability/figures/exp_fig3_feature_group_shares.png)  
*Figure 8 — Domain-Block (`L`, `H`, `D`) Attribution Shares Across `A`, `B`, `C`, `C-S1`, and `C-S2`, showing lifestyle compression upon adding health indicators and partial rebound under `S2`. Source: `python -m src.evaluation.explainability` (`exp_fig3_feature_group_shares.png`).*

![Figure 9: SHAP Dependence Plots](../artifacts/phase3/explainability/figures/exp_fig4_xgb_c_dependence.png)  
*Figure 9 — SHAP Dependence Scatter Plots for `GenHlth`, `BMI`, `Age`, and `HighBP` (`XGBoost Primary C`), showing non-linear risk curvature across `BMI` and older `Age` brackets. Source: `python -m src.evaluation.explainability` (`exp_fig4_xgb_c_dependence.png`).*

### Anonymous Local Case Explanations (`Primary C`)

Four representative median-probability test records (`local_selected_observations.csv`, under frozen `XGBoost C` $\tau^*_{\text{F1}} = 0.23$) illustrate local additive behavior (all strictly anonymous BRFSS survey rows):

- **TP (`row_id=158678`, `y_true=1`, XGB `p=0.4020`, RF `0.3738`, LR `0.3855`):** Positive drivers `GenHlth=4` (`+0.646`), `Age=12` (`+0.505`), `Income=1` (`+0.349`), `HighBP=1` (`+0.348`), `HeartDisease=1` (`+0.328`), `BMI=31` (`+0.321`) override `HighChol=0` (`-0.188`).
- **TN (`row_id=30895`, `y_true=0`, XGB `p=0.0395`, RF `0.0417`, LR `0.0513`):** Negative drivers `GenHlth=2` (`-0.344`), `Age=6` (`-0.338`), `HighBP=0` (`-0.252`), `Income=8` (`-0.215`) keep output low despite `HighChol=1` (`+0.318`) and `BMI=30` (`+0.244`).
- **FP (`row_id=34325`, `y_true=0`, XGB `p=0.3314`, RF `0.3708`, LR `0.4023`):** Triggered above cutoff by `GenHlth=5` (`+0.916`), `HighBP=1` (`+0.494`), `Education=2` (`+0.458`), `HighChol=1` (`+0.417`), `Age=10` (`+0.306`), `Income=1` (`+0.252`) despite lean `BMI=19` (`-0.767`).
- **FN (`row_id=80687`, `y_true=1`, XGB `p=0.1296`, RF `0.1652`, LR `0.1374`):** Elevated by `BMI=36` (`+0.803`) and `HighChol=1` (`+0.300`), yet pulled below both `tau_F1` and `tau_screen` by `GenHlth=2` (`-0.390`) and `HighBP=0` (`-0.332`).

| TP (`row_id=158678`) | TN (`row_id=30895`) |
| :---: | :---: |
| ![TP Local SHAP](../artifacts/phase3/explainability/figures/local_fig1_tp.png) | ![TN Local SHAP](../artifacts/phase3/explainability/figures/local_fig2_tn.png) |
| **FP (`row_id=34325`)** | **FN (`row_id=80687`)** |
| ![FP Local SHAP](../artifacts/phase3/explainability/figures/local_fig3_fp.png) | ![FN Local SHAP](../artifacts/phase3/explainability/figures/local_fig4_fn.png) |

*Figure 10 — Local SHAP Waterfall Explanations for Anonymous Primary Test Records `158678` (TP), `30895` (TN), `34325` (FP), and `80687` (FN) on `XGBoost Primary C` (base log-odds `-2.695`). These attributions reflect statistical model mechanics under correlated survey predictors—not causation or clinical importance. Source: `python -m src.evaluation.explainability` (`local_fig1..4_*.png`).*

---

## 13. Calibration Analysis

All `39` test prediction files (`10` primary + `3` dedup × `3` model families) were audited on their original native probabilities (`calibration_manifest.json`: `"post_hoc_calibration_applied": false`; no Platt or isotonic recalibration was fitted because `reports/phase3_modeling_protocol.md` did not authorize post-hoc fitting).

### 13.1 Primary `C` Calibration Comparison (`n_test = 37,867`, Observed Prevalence = `0.139726`)

| Model Family | Selected Config (Weighting) | Mean `y_prob` | CITL Diff | Brier Score | BSS vs `0.1202` | Log Loss | Calib Slope | Interc @ Slope=1 | Uniform ECE-10 | Quantile ECE-10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **XGBoost** | `xgb_d5_lr0.05_unweighted` (`unit`) | `0.139141` | `-0.000585` | **`0.096558`** | **`+0.1967`** | **`0.311383`** | **`0.9973`** | `+0.0061` | **`0.005237`** | **`0.004121`** |
| **Random Forest** | `rf_d16_leaf20_unweighted` (`None`) | `0.139199` | `-0.000527` | `0.097017` | `+0.1929` | `0.313372` | `1.1297` | `+0.0053` | `0.009303` | `0.010362` |
| **Logistic Reg.** | `lr_c0.1_unweighted` (`None`) | `0.139148` | `-0.000578` | `0.098257` | `+0.1826` | `0.317151` | `1.0114` | `+0.0059` | `0.007308` | `0.009533` |

Unweighted `XGBoost C` exhibits the lowest Brier score (`0.0966`), lowest log-loss (`0.3114`), closest-to-unit logistic slope (`0.9973`), and lowest quantile ECE (`0.0041`). `Random Forest C` shows mild probability compression (`slope = 1.1297`) typical of `min_samples_leaf=20` bagging.

### 13.2 Root-Cause Resolution: The `Primary C-S2` XGBoost Brier Anomaly (`0.1827`)

In `Primary C-S2 XGBoost`, validation PR-AUC selected `xgb_d3_lr0.1_balanced` (`scale_pos_weight = 6.184476`, `val PR-AUC = 0.405036`, `val Brier = 0.183519`) over `xgb_d3_lr0.05_unweighted` (`val PR-AUC = 0.404575`, `val Brier = 0.099702`) by `+0.000461`. Audit diagnostics (`cs2_anomaly_investigation.json`) confirm zero alignment or formula defects: inverse class weighting $w = 6.1845$ shifts model log-odds by $+\ln(w) = +1.8220$. On test data, logistic slope remains intact at `0.9926` while intercept-at-slope-1 shifts to `-1.8108` ($\approx -\ln w$), inflating mean predicted probability from `0.1397` to `0.3921`, uniform ECE to `0.2524`, and Brier to `0.1827` (`BSS = -0.5197`). Exactly the same prior-odds offset appears in all `8` cost-weighted winners (`XGB` `D0, A0, A, C-S2`, `dedup C`; `RF` `D0, A0`, `dedup A`: Brier `0.1809–0.2398`), whereas all `31` unweighted winners stay near `intercept ≈ 0` (`BSS +0.0205` to `+0.1967`). **Consequently, raw probabilities from class-weighted configurations must never be interpreted as calibrated prevalence estimates or clinical risk probabilities**, even though thresholded operating points (`tau_F1`, `tau_screen`) frozen on validation data remain unaffected.

![Figure 11: Primary C Reliability Diagrams](../artifacts/phase3/calibration/figures/cal_fig1_primary_c_reliability.png)  
*Figure 11 — Quantile Reliability Diagrams and Predicted Probability Histograms for `Primary C` (`Logistic Regression`, `Random Forest`, `XGBoost`). Source: `python -m src.evaluation.calibration` (`cal_fig1_primary_c_reliability.png`).*

![Figure 12: C-S2 XGBoost Anomaly Diagnostic](../artifacts/phase3/calibration/figures/cal_fig3_cs2_anomaly_diagnostic.png)  
*Figure 12 — Root-Cause Diagnostic for `Primary C-S2` XGBoost (`xgb_d3_lr0.1_balanced` vs. `xgb_d3_lr0.05_unweighted` validation selection trade-off and reliability curve offset). Source: `python -m src.evaluation.calibration` (`cal_fig3_cs2_anomaly_diagnostic.png`).*

![Figure 13: Calibration Slope vs Intercept Across 39 Runs](../artifacts/phase3/calibration/figures/cal_fig4_calibration_slope_intercept.png)  
*Figure 13 — Calibration Slope vs. Intercept-at-Slope-1 Across All `39` Runs, showing tight separation between unweighted models (`intercept ≈ 0`) and cost-weighted models (`intercept ≈ -ln(w)`). Source: `python -m src.evaluation.calibration` (`cal_fig4_calibration_slope_intercept.png`).*

---

## 14. Discussion

1. **Dominance of Health Indicators (`H`):** Cardiometabolic and perceived health indicators (`GenHlth`, `HighBP`, `BMI`, `HighChol`) drive the vast majority of cross-sectional classification signal (`B vs. A`: `+0.1507` to `+0.1667` PR-AUC, `B vs. D0`: `+0.1645` to `+0.1800` PR-AUC, `p_holm = 0.0240`). Excluding healthcare-access flags (`S1`) barely alters performance (`<= 0.0032` PR-AUC), whereas excluding downstream symptoms/general health (`S2`) drops PR-AUC by `~0.029–0.033`, confirming that self-rated general health encodes heavy cross-sectional illness burden.
2. **Incremental Value of Lifestyle Variables (`L`) — Statistical vs. Practical Significance:** Adding the `5` binary lifestyle variables raises PR-AUC cleanly beyond demographics alone (`A vs. D0`: `+0.0133` to `+0.0140`, `p_holm = 0.0240`), yet on top of `H+D` (`C vs. B`), the incremental lift narrows to `+0.0028` (LR, `p_holm = 0.0240`), `+0.0038` (XGB, `p_holm = 0.0360`), and non-significant `+0.0027` (RF, `p_holm = 0.1000`). Because `n_test = 37,867` provides high statistical power, gains of `0.003–0.004` PR-AUC achieve Holm significance without representing a transformative screening shift—directly explained by SHAP showing lifestyle share contracting from `26.55%` (`XGB A`) to `5.04%` (`XGB C`) once correlated anthropometric and health-status indicators are conditioned upon.
3. **Model Family Strengths:** Non-linear tree ensembles significantly outperform Logistic Regression when health interactions are present (`+0.0200` to `+0.0224` PR-AUC on `B` and `C`, `p_holm = 0.0240`), driven by thresholded/curved risk relationships such as `BMI` and `Age`. However, XGBoost and Random Forest achieve statistically indistinguishable test PR-AUC across `A`, `B`, and `C` (`p_holm >= 0.2160`), even though XGBoost attains modestly higher ROC-AUC (`+0.0017` to `+0.0019`, `p_holm = 0.0240`) and slightly tighter probability calibration on `Primary C` (`ECE = 0.0041` vs. `0.0104`).
4. **Discrimination vs. Calibration:** PR-AUC is invariant to monotonic log-odds shifts (`C-S2` `xgb_d3_lr0.1_balanced` won validation PR-AUC by `+0.00046` while doubling Brier from `~0.10` to `0.1827`). Decoupling ranking from probability accuracy reinforces the necessity of auditing calibration separately and avoiding misinterpretation of cost-weighted scores.
5. **SHAP Utility and Correlated-Predictor Caveats:** Matched interventional explainers successfully exposed model mechanics (e.g., `S2` mediation shift, non-linear `BMI` weighting, and high-`BMI`/good-`GenHlth` false negatives), while Spearman feature clustering (`0.42–0.45`) underscores that SHAP shares reflect model usage under off-manifold perturbation rather than isolated causal leverage.
6. **Imbalance & Cross-Sectional Consequences:** Threshold tuning on `val` (`tau_F1 ≈ 0.23`, `tau_screen ≈ 0.16` unweighted) raised screening recall from `11%–16%` (at `0.50`) to `~74%–75%` at `~75%` specificity (`~32.4%` PPV, `~2.3×` base rate), yet cross-sectional co-occurrence (`CholCheck`, inverse `HvyAlcoholConsump`) reminds us that behavioral signals may reflect post-diagnosis behavior changes rather than pre-onset etiology.

---

## 15. Limitations and Threats to Validity

1. **Cross-Sectional Survey Design:** All predictors and outcomes were collected concurrently; temporal precedence cannot be established.
2. **No Future-Onset Labels:** Models classify existing reported diabetes/prediabetes status and **do not** predict future diabetes incidence.
3. **Combined Target Definition (`Diabetes_binary = 1`):** Merges prediabetes and diabetes without differentiating Type 1, Type 2, or gestational history.
4. **Self-Reported Survey Variables:** Recall error, response heaping (`MentHlth`/`PhysHlth`), self-reported `BMI`, and undiagnosed diabetes mislabeled as `0` limit precision.
5. **Adult-Only Population (`18+`):** BRFSS excludes children and adolescents; **these results cannot validate a pediatric model or a Type 1 diabetes prevention model**.
6. **U.S.-Specific Population Bias:** Reflects non-institutionalized U.S. BRFSS 2014 respondents (over-representing higher-income, college-educated, older adults); international or clinic populations require independent validation.
7. **Class Imbalance (`6.18 : 1`):** Constrains maximum achievable positive predictive value (`~0.32–0.39` at operating cutoffs).
8. **Lack of Respondent Identifiers:** UCI BRFSS rows lack person IDs, preventing definitive separation of coincidental covariate collisions from repeat respondents.
9. **Duplicate & Conflicting-Label Profiles:** `24,206` duplicate rows and `1,566` contradictory profiles create a `0.65%` irreducible classification noise floor.
10. **Correlated Predictors:** Multi-collinearity (`0.30–0.45` across `GenHlth`/`PhysHlth`/`DiffWalk`/`Income`/`Education`/`Age`/`HighBP`) complicates regression weights and splits SHAP credit across correlated features.
11. **Model Attribution Limitations:** Interventional SHAP breaks inter-feature correlations off-manifold and describes *model* reliance, not biological etiology.
12. **No Causal Inference:** Neither regression coefficients, bootstrap differences, nor SHAP values support causal intervention claims.
13. **Lack of External Clinical Validation:** No prospective clinical cohort, physician chart audit, or laboratory biomarker (HbA1c/FPG) benchmark has been conducted.
14. **Calibration Limitations:** Cost-weighted winners exhibit large positive probability bias (`Brier = 0.18–0.24`), and no post-hoc calibration curve was applied on independent data.
15. **Generalization Uncertainty:** Frozen validation thresholds (`tau_screen`) can experience slight recall drift near `0.75` (`0.740–0.748`) under out-of-sample test variance and would shift under different population prevalences.

---

## 16. Conclusion

Returning directly to our primary research question—*"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"*—the completed Phase 1–3 evidence establishes:

1. **Yes, with an asymmetric magnitude:** Combining all `21` predictors (`C = L+H+D`) produces a **large, clinically meaningful improvement over lifestyle-plus-demographics alone (`C vs. A`: `+0.1536` to `+0.1694` PR-AUC, `p_holm = 0.0240`)**, demonstrating that health indicators (`H`) carry the dominant discriminative signal (`65%–75%` of SHAP attribution). Adding the `5` coarse self-reported lifestyle flags on top of health indicators and demographics (`C vs. B`) yields a **statistically significant but practically small incremental improvement in XGBoost (`+0.0038` PR-AUC, `p_holm = 0.0360`) and Logistic Regression (`+0.0028`, `p_holm = 0.0240`)**, and does not survive Holm correction in Random Forest (`+0.0027`, `p_holm = 0.1000`).
2. **Tree Ensembles vs. Linear Baseline:** Both XGBoost and Random Forest significantly outperform Logistic Regression by `~+0.020–0.022` PR-AUC when clinical health indicators are included (`B` and `C`), while XGBoost and Random Forest perform comparably on test PR-AUC (`0.4383` vs. `0.4359`, `p_holm = 0.3520`).
3. **What Remains Unknown:** Whether richer quantitative behavioral measurements (e.g., accelerometer activity, calibrated nutrition, sleep), laboratory biomarkers, or longitudinal incident labels would yield much larger behavioral predictive gains remains open for prospective study.

---

## 17. Future Work

The following next steps remain strictly separated from completed Phase 1–3 contributions:

1. **Longitudinal Cohort Evaluation:** Evaluate true **future diabetes-onset prediction** using prospective cohorts with incident follow-up labels and time-to-event modeling.
2. **External Clinical & International Validation:** Test generalization across independent clinical datasets containing laboratory HbA1c/fasting plasma glucose measurements and non-U.S. populations.
3. **Post-Hoc Calibration on Independent Data:** Where cost-weighted or miscalibrated probability scores are considered, fit and evaluate Platt scaling or isotonic regression strictly within an explicitly pre-registered held-out calibration split.
4. **Richer Behavioral Measurement:** Incorporate continuous diet, step-count/wearable, and sleep-duration features rather than `0/1` coarse survey flags.
5. **Pediatric-Specific Research:** Any pediatric or adolescent diabetes prevention research requires dedicated pediatric datasets and clinical governance; adult BRFSS models must not be adapted to minors.
6. **Preventive Health Application Integration:** Subsequent application-layer engineering of the DiaPrevent platform should remain framed around educational risk awareness and screening readiness, subject to privacy, security, calibration guardrails, and formal clinical oversight.

---

## 18. References

[1] Centers for Disease Control and Prevention (CDC), *National Diabetes Statistics Report*, U.S. Department of Health and Human Services. [Online]. Available: https://www.cdc.gov/diabetes/php/data-research/index.html

[2] F. Pedregosa, G. Varoquaux, A. Gramfort, V. Michel, B. Thirion, O. Grisel, M. Blondel, P. Prettenhofer, R. Weiss, V. Dubourg, J. Vanderplas, A. Passos, D. Cournapeau, M. Brucher, M. Perrot, and É. Duchesnay, "Scikit-learn: Machine Learning in Python," *Journal of Machine Learning Research*, vol. 12, pp. 2825–2830, 2011. DOI: `10.48550/arXiv.1201.0490`

[3] L. Breiman, "Random Forests," *Machine Learning*, vol. 45, no. 1, pp. 5–32, 2001. DOI: `10.1023/A:1010933404324`

[4] T. Chen and C. Guestrin, "XGBoost: A Scalable Tree Boosting System," in *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '16)*, 2016. DOI: `10.1145/2939672.2939785`

[5] S. Holm, "A simple sequentially rejective multiple test procedure," *Scandinavian Journal of Statistics*, vol. 6, no. 2, pp. 65–70, 1979.

[6] S. M. Lundberg and S.-I. Lee, "A Unified Approach to Interpreting Model Predictions," in *Advances in Neural Information Processing Systems (NeurIPS)*, 2017. DOI: `10.48550/arXiv.1705.07874`

[7] Centers for Disease Control and Prevention (CDC) / UCI Machine Learning Repository, *CDC Diabetes Health Indicators* (Dataset ID `891`), Last updated Nov. 3, 2023. DOI: `10.24432/C53919`. [Online]. Available: https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators

[8] Centers for Disease Control and Prevention (CDC), *Behavioral Risk Factor Surveillance System (BRFSS): 2014 Annual Survey Data and Documentation*. [Online]. Available: https://www.cdc.gov/brfss/annual_data/annual_2014.html

[9] N. R. Burrows, I. Hora, L. S. Geiss, E. W. Gregg, and A. Albright, "Incidence of End-Stage Renal Disease Attributed to Diabetes Among Persons with Diagnosed Diabetes — United States and Puerto Rico, 2000–2014," *Morbidity and Mortality Weekly Report (MMWR)*, vol. 66, no. 43, 2017. [Online]. Available: https://www.cdc.gov/mmwr/volumes/66/wr/mm6643a2.htm

[10] Q. McNemar, "Note on the sampling error of the difference between correlated proportions or percentages," *Psychometrika*, vol. 12, no. 2, pp. 153–157, 1947.

---

## 19. Reproducibility Appendix

### 19.1 Verified Software Environment & Seeds

- **Python Version:** `3.11.15` (dedicated `.venv` inside repository root)
- **Random Seed:** `42` (split generation, hyperparameter configurations, stratified bootstrap resampling, SHAP background & test subsampling)
- **Pinned/Verified Package Versions (Manifests & `requirements.txt`):** `ucimlrepo>=0.0.7`, `scikit-learn==1.9.1`, `xgboost==3.2.0`, `shap==0.51.0`, `numpy==2.4.6`, `pandas==3.1.2`, `scipy==1.17.1`, `matplotlib==3.11.2`, `joblib==1.6.0`, `pytest==9.2.0`

### 19.2 End-to-End Reproduction Commands (From Repository Root)

```powershell
# 0. Environment setup (Windows PowerShell)
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 1. Phase 1: Acquire raw UCI ID 891 dataset & execute EDA notebook
python src/data/acquire_dataset.py
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=python3 notebooks/01_dataset_exploration.ipynb

# 2. Phase 2: Generate locked primary, deduplicated, and sensitivity splits & manifests
python -m src.data.prepare_datasets

# 3. Phase 3 (Steps 2-4): Train & evaluate LR, RF, XGBoost (57 total runs)
python -m src.models.logistic_regression
python -m src.models.random_forest
python -m src.models.xgboost

# 4. Phase 3 (Steps 5-6): Statistical testing, calibration audit & SHAP explainability
python -m src.evaluation.model_comparison
python -m src.evaluation.calibration
python -m src.evaluation.explainability

# 5. Full automated integrity & regression test suite (53+ tests)
python -m pytest -v
```

### 19.3 Artifact Locations, SHA-256 Checksums & Chronological Git History

Generated data and binary artifacts reside locally under gitignored `data/` and `artifacts/phase3/`. Verified SHA-256 checksums anchoring all downstream analyses:

- `data/raw/diabetes_health_indicators.csv`: `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`
- `data/processed/manifests/primary_split_manifest.csv`: `294D56BAB61CD98C35A1008FE67F67303A3084B839779E15DF8FB10AB97EF6B0`
- `data/processed/manifests/dedup_split_manifest.csv`: `94D7800FF14888B69C16FA7562B58B0373B8262C5ADA8B8A93644B4CAE4DB6F4`
- `data/processed/manifests/sensitivity_splits.csv`: `380F1F1A91CF24E11F84180D7ED663EB2FF18E40C4F18856D67110F189D85F3C`
- `artifacts/phase3/logistic_regression/summary/run_manifest.json`: `563D9189A0B6CB8159010FD97799C5F706578B6D717B8209082BDED40D6C0F4B`
- `artifacts/phase3/random_forest/summary/run_manifest.json`: `396BAC5ABCB0F6B453AA205761F12C2A51FBD026E9FEC365CE9E7F6C0134AC50`
- `artifacts/phase3/xgboost/summary/run_manifest.json`: `5E91B471BAE7BBA95F0695B8990E201E4AB281C103DD29DD0AC5F1FDA3C19295`
- `artifacts/phase3/model_comparison/comparison_manifest.json`: `22191E04DD36D40B173789BC77B09A7D65297AF3A31823463CF5459EE2DCF658`
- `artifacts/phase3/calibration/calibration_manifest.json`: `647DBB35079DA73326D04965972FD92930FAB9755326F4A8FA38C5F0CE89AB13`
- `artifacts/phase3/explainability/explainability_manifest.json`: `0E21C4156F787EA7BC2947CBC381FB4C41FAC755D098BEA1A1EED7FAF8839BEF`

| Stage | Commit Hash | Message |
|---|---|---|
| Phase 1 | `467f746` .. `5fb850b` | Structure, UCI acquisition, EDA notebook, dataset profile & Phase 1 docs |
| Phase 2 | `9f402cd` .. `0e449ce` | Dual-control research protocol, modular preprocessing/splitting & protocol audit |
| Phase 3 (Step 1) | `b3d620a` .. `8334955` | Modeling protocol, evaluation safeguards, comparison counts & sensitivity inference rules |
| Phase 3 (Steps 2–4) | `0b505f5`, `870d527`, `0ac4140`, `52480c1` | Logistic Regression, LR reproducibility polish, Random Forest & XGBoost experiments |
| Phase 3 (Step 5) | `8d44e3c` | Paired bootstrap (`B=1,000`), Holm correction & McNemar testing (`artifacts/phase3/model_comparison/`) |
| Phase 3 (Step 6) | `162c89b` | Calibration audit (`39` runs) & SHAP explainability (`13` models) |
