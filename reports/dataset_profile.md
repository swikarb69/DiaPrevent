# DiaPrevent — Phase 1 Dataset Profile & Research Assessment

**Project:** DiaPrevent — AI-Assisted Diabetes Risk Assessment and Preventive Health Platform  
**Report File:** `reports/dataset_profile.md`  
**Access Date:** 2026-12-16  
**Source Verification:** Official UCI Machine Learning Repository (`ucimlrepo` ID `891`) and executed exploratory notebook (`notebooks/01_dataset_exploration.ipynb`)

---

## 1. Dataset Overview

| Attribute | Verified Value |
|---|---|
| **Dataset Name** | CDC Diabetes Health Indicators |
| **UCI Dataset ID** | `891` |
| **Dataset DOI** | `10.24432/C53919` |
| **Official UCI URL** | https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators |
| **Upstream Survey Source** | Centers for Disease Control and Prevention (CDC) — Behavioral Risk Factor Surveillance System (BRFSS) 2014 annual survey data |
| **Last Updated (UCI)** | `Fri Nov 03 2023` |
| **Dimensions (Local Raw CSV)** | `253,680` rows x `22` columns (`21` features + `1` target) |
| **UCI Raw Table Note** | UCI also provides a sequential row identifier `ID` (`0` to `253,679`); `src/data/acquire_dataset.py` combines the `21` feature columns and `1` target column into `data/raw/diabetes_health_indicators.csv`. |
| **Population Represented** | Non-institutionalized U.S. **adults** aged 18 years and older |
| **Collection Context** | Cross-sectional telephone health survey (BRFSS) |
| **License & Redistribution** | UCI dataset page states *"See linked dataset for licensing info"*; raw CSV files are excluded from GitHub and acquired directly from UCI via `ucimlrepo`. |

### Target Variable & Exact Interpretation

The target column is **`Diabetes_binary`**:

- **`Diabetes_binary = 0`**: No diabetes (`218,334` rows, `86.07%`).
- **`Diabetes_binary = 1`**: **Prediabetes OR diabetes** (`35,346` rows, `13.93%`).

> **Critical Interpretation Rules:**
> 1. **This is NOT a confirmed-diabetes-only target.** Class `1` combines both prediabetes and diagnosed diabetes and does not distinguish Type 1, Type 2, or prior gestational diabetes.
> 2. **This dataset does NOT predict future diabetes onset.** Because all survey answers and diabetes status were recorded at the same point in time (cross-sectional data), models trained on this dataset perform **current diabetes-status classification**, not longitudinal future-onset forecasting.

*(Note: While the free-text abstract returned by the UCI metadata API mentions "35 features" and three classes, the actual tabular payload served by UCI for Dataset ID `891` contains `21` features and the binary `Diabetes_binary` target.)*

---

## 2. Complete Feature Dictionary

Understanding variable measurement scales is essential before preprocessing or modeling:

- **Binary Indicators (`14` features + target):** Two-state `0` / `1` flags (no/yes or female/male).
- **Encoded Ordinal Categories (`4` features):** `GenHlth` (`1–5`), `Age` (`1–13`), `Education` (`1–6`), and `Income` (`1–8`). Even though they are stored as integers, **they are ordered buckets, NOT exact continuous measurements** (for example, `Age = 2` does not mean twice `Age = 1`, and `Income` brackets have unequal dollar widths).
- **Discrete Numerical / Count Measurements (`3` features):** `BMI` (integer $\text{kg/m}^2$), `MentHlth` (`0–30` days), and `PhysHlth` (`0–30` days).

| # | Feature | Official Meaning (UCI / CDC BRFSS) | Dtype | Valid / Observed Values | Variable Type | Domain Group | Potential Relevance |
|---|---|---|---|---|---|---|---|
| 1 | `HighBP` | High blood pressure indicator (`0` = no high BP, `1` = high BP) | `int64` | `{0, 1}` | Binary indicator | Health / Clinical | Hypertension frequently co-occurs with insulin resistance and metabolic syndrome. |
| 2 | `HighChol` | High cholesterol indicator (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Health / Clinical | Dyslipidemia is closely associated with cardiometabolic risk and Type 2 diabetes. |
| 3 | `CholCheck` | Cholesterol check within the past 5 years (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Healthcare Access | Captures preventive screening and clinical monitoring (often higher after diagnosis). |
| 4 | `BMI` | Body Mass Index derived from self-reported height and weight | `int64` | `12` to `98` | Numerical measurement (discrete) | Health / Anthropometric | Higher BMI is strongly associated with insulin resistance and Type 2 diabetes. |
| 5 | `Smoker` | Smoked at least 100 cigarettes (5 packs) in entire life (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Lifestyle | Tobacco exposure is linked to systemic inflammation and cardiometabolic risk. |
| 6 | `Stroke` | Ever told you had a stroke (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Health / Clinical | Macrovascular comorbidity associated with chronic cardiometabolic disease. |
| 7 | `HeartDiseaseorAttack` | Coronary heart disease (CHD) or myocardial infarction (MI) (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Health / Clinical | Cardiovascular comorbidity sharing overlapping risk pathways with diabetes. |
| 8 | `PhysActivity` | Physical activity in past 30 days, not including job (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Lifestyle | Leisure-time physical activity supports glucose metabolism and weight control. |
| 9 | `Fruits` | Consume fruit 1 or more times per day (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Lifestyle | Coarse dietary-habit indicator; does not capture quantity, fiber, or added sugar. |
| 10 | `Veggies` | Consume vegetables 1 or more times per day (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Lifestyle | Coarse dietary-habit indicator reflecting daily vegetable intake. |
| 11 | `HvyAlcoholConsump` | Heavy drinkers: men >14 drinks/week, women >7 drinks/week (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Lifestyle | Alcohol consumption pattern; cross-sectional rates may shift after diagnosis. |
| 12 | `AnyHealthcare` | Any health care coverage such as insurance or HMO (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Healthcare Access | Reflects healthcare coverage needed for screening and diagnosis. |
| 13 | `NoDocbcCost` | Needed to see a doctor in past 12 months but could not due to cost (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Healthcare Access | Financial barrier to medical care; may affect diagnosis rates and management. |
| 14 | `GenHlth` | Self-rated general health (`1` = excellent, `2` = very good, `3` = good, `4` = fair, `5` = poor) | `int64` | `1` to `5` | Encoded ordinal category | Health Status | Broad subjective health indicator capturing overall chronic illness burden. |
| 15 | `MentHlth` | Days in past 30 days mental health (stress, depression, emotions) was not good | `int64` | `0` to `30` *(UCI text notes `1–30`; `0` = zero days)* | Numerical count (discrete) | Health Status | Measures recent psychological stress and emotional health burden. |
| 16 | `PhysHlth` | Days in past 30 days physical health (illness and injury) was not good | `int64` | `0` to `30` *(UCI text notes `1–30`; `0` = zero days)* | Numerical count (discrete) | Health Status | Measures recent physical illness/symptom burden. |
| 17 | `DiffWalk` | Serious difficulty walking or climbing stairs (`0` = no, `1` = yes) | `int64` | `{0, 1}` | Binary indicator | Health / Functional | Functional mobility limitation linked to age, BMI, and chronic conditions. |
| 18 | `Sex` | Respondent sex (`0` = female, `1` = male) | `int64` | `{0, 1}` | Binary indicator | Demographics | Captures demographic and care-seeking differences across sexes. |
| 19 | `Age` | 13-level adult age category (`_AGEG5YR`: `1` = 18–24 ... `9` = 60–64 ... `13` = 80 or older) | `int64` | `1` to `13` | Encoded ordinal category | Demographics | Diabetes prevalence rises across adult age brackets; excludes `<18` years. |
| 20 | `Education` | Highest education (`EDUCA`: `1` = Never/K, `2` = Elem, `3` = Some HS, `4` = HS/GED, `5` = Some college, `6` = College 4+ yrs) | `int64` | `1` to `6` | Encoded ordinal category | Demographics | Socioeconomic indicator linked to health literacy, diet, and preventive care. |
| 21 | `Income` | Household income bracket (`INCOME2`: `1` = <\$10k ... `5` = <\$35k ... `8` = >=\$75k) | `int64` | `1` to `8` | Encoded ordinal category | Demographics | Socioeconomic indicator linked to nutrition access, stress, and healthcare access. |

---

## 3. Verified Exploratory Data Analysis (EDA) Findings

All statistics below were directly verified in `notebooks/01_dataset_exploration.ipynb`:

### Dataset Completeness & Class Distribution
- **Combined Dimensions:** `253,680` rows and `22` columns (`21` features + `Diabetes_binary`).
- **Missing Values:** `0` missing values across all columns (`100%` non-null).
- **Domain Range Validation:** `0` out-of-range values across all `22` columns.
- **Duplicate Rows (Exact 22-Column Matches):** `24,206` duplicate rows beyond the first occurrence (`9.54%` of the dataset; `35,575` total rows, or `14.02%`, participate in duplicate profiles). Within classes, duplicates account for `23,957` rows (`10.97%`) in class `0` and `249` rows (`0.70%`) in class `1`.
- **Target Class Distribution (`Diabetes_binary`):**
  - **Class `0` (No diabetes):** `218,334` (`86.07%`)
  - **Class `1` (Prediabetes or diabetes):** `35,346` (`13.93%`)
  - **Class Imbalance Ratio:** `6.18 : 1` (majority-to-minority).

### Key Distribution & Subgroup Findings
- **BMI:** Mean `28.38`, median `27.0`, standard deviation `6.61`, range `12` to `98` (right-skewed, `skewness = 2.12`). Class `1` respondents show higher BMI (mean `31.94`, median `31.0`) than class `0` respondents (mean `27.81`, median `27.0`).
- **Zero-Inflated Health-Day Counts:** `69.25%` of respondents report `0` poor mental health days (`MentHlth`), and `63.09%` report `0` poor physical health days (`PhysHlth`), with spikes at `30` days and rounded intervals (`5`, `10`, `15`, `20`). Class `1` reports higher mean `PhysHlth` (`7.95` vs `3.64` days) and `MentHlth` (`4.46` vs `2.98` days).
- **Age & Socioeconomic Gradients:** `Diabetes_binary = 1` prevalence increases from `1.37%` (`Age = 1`, `18–24`) to `21.85%` (`Age = 11`, `70–74`), then tapers slightly to `18.48%` (`Age = 13`, `80+`). Prevalence rises monotonically across `GenHlth` from `2.52%` (`Excellent`) to `37.89%` (`Poor`), and declines with higher `Income` (`24.29%` at `<$10k` and `26.19%` at `<$15k` vs `7.96%` at `>=$75k`) and `Education` (`29.26%` at elementary vs `9.69%` at college graduate).
- **Binary Indicator Differences (`Feature = 1` vs `Feature = 0` Target Rate):**
  - `HeartDiseaseorAttack`: `32.97%` vs `11.95%` (`+21.02` percentage points)
  - `DiffWalk`: `30.75%` vs `10.53%` (`+20.21` pp)
  - `Stroke`: `31.75%` vs `13.18%` (`+18.57` pp)
  - `HighBP`: `24.45%` vs `6.04%` (`+18.41` pp)
  - `HighChol`: `22.01%` vs `7.98%` (`+14.03` pp)
  - `CholCheck`: `14.37%` vs `2.54%` (`+11.83` pp)
  - `HvyAlcoholConsump`: `5.84%` vs `14.42%` (`-8.58` pp)

### Leading Cross-Sectional Spearman Associations with `Diabetes_binary`

The following values are **cross-sectional Spearman rank correlations (`rho`)** computed across all `253,680` records. They measure statistical co-occurrence in survey responses—**they are NOT causal effects and NOT machine learning feature importance scores**:

| Feature | Spearman `rho` with `Diabetes_binary` | Direction in Cross-Sectional Data |
|---|---|---|
| `GenHlth` | `0.2877` | Worse self-rated health correlates with higher reported diabetes/prediabetes rate |
| `HighBP` | `0.2631` | Reported high blood pressure co-occurs with higher target rate |
| `BMI` | `0.2263` | Higher BMI correlates with higher target rate |
| `DiffWalk` | `0.2183` | Difficulty walking co-occurs with higher target rate |
| `HighChol` | `0.2003` | Reported high cholesterol co-occurs with higher target rate |
| `Age` | `0.1777` | Older adult age brackets show higher prevalence |
| `HeartDiseaseorAttack` | `0.1773` | Reported CHD/MI co-occurs with higher target rate |
| `Income` | `-0.1633` | Higher household income brackets show lower prevalence |

Strongest inter-feature Spearman correlations (indicating shared variance/redundancy):
- `Income` and `Education`: `0.4520`
- `PhysHlth` and `GenHlth`: `0.4518`
- `DiffWalk` and `GenHlth`: `0.4228`
- `DiffWalk` and `PhysHlth`: `0.4150`
- `Income` and `GenHlth`: `-0.3543`
- `Age` and `HighBP`: `0.3445`

---

## 4. Data Quality & Methodological Observations

1. **Duplicate Records (`24,206` rows, `9.54%`):**  
   Because the dataset has no unique respondent identifier (`ID` in UCI is just `0..253,679`) and `18` of the `21` features are binary or coarsely bucketed, distinct survey participants can legitimately report identical combinations of answers. Therefore, **we must not assume duplicate rows are erroneous data**. At the same time, identical feature+target rows appearing in both training and test splits during Phase 2 could artificially inflate evaluation metrics, so Phase 2 should inspect both raw and deduplicated split behavior.
2. **Class Imbalance (`6.18 : 1`):**  
   With `86.07%` negative cases, naive accuracy is uninformative. Downstream modeling must evaluate precision-recall curves (PR-AUC), ROC-AUC, sensitivity/recall, F1, and probability calibration.
3. **Self-Reported Measurements & Response Artifacts:**  
   All variables rely on telephone self-reports. Self-reported height/weight produces extreme `BMI` values (up to `98`), and `MentHlth`/`PhysHlth` show rounding/heaping at `5`, `10`, `15`, `20`, and `30` days.
4. **Ordinal Encodings (`Age`, `Education`, `Income`, `GenHlth`):**  
   Treating integer category codes (`1–13`, `1–6`, `1–8`, `1–5`) as linear continuous quantities can distort linear models and distance-based methods unless carefully encoded or evaluated.
5. **Collinearity & Feature Redundancy:**  
   General health (`GenHlth`), physical health days (`PhysHlth`), and mobility difficulty (`DiffWalk`) form a strongly correlated cluster (`0.42–0.45`), as do `Income` and `Education` (`0.45`).
6. **Post-Diagnosis Effects, Leakage & Reporting Bias:**  
   - `CholCheck` (`14.37%` vs `2.54%` positive rate) reflects healthcare engagement and routine monitoring—patients who see doctors regularly or already have diabetes are far more likely to have had a cholesterol check. Treating it as a causal risk factor would introduce diagnostic/care-seeking leakage.
   - `HvyAlcoholConsump` shows a *negative* association (`rho = -0.0571`, `5.84%` rate among heavy drinkers vs `14.42%` among non-heavy drinkers), likely reflecting post-diagnosis lifestyle reduction, clinical advice, survivorship bias, or under-reporting rather than a protective effect.

---

## 5. Research Limitations

1. **Cross-Sectional Design (No Temporal Precedence):** Because predictors and `Diabetes_binary` were measured simultaneously, the data cannot show whether a factor preceded diabetes or resulted from it, and cannot validate future diabetes-onset prediction.
2. **Combined Target Definition:** `Diabetes_binary = 1` merges prediabetes and diabetes, preventing separate modeling of prediabetes vs. Type 1 vs. Type 2 diabetes.
3. **Adult-Only Population:** The lowest `Age` bracket is `18–24`. This dataset provides **no evidence or validity for pediatric or adolescent diabetes screening**.
4. **Survey Indicators vs. Clinical Laboratory Biomarkers:** There are no laboratory measurements (HbA1c, fasting plasma glucose, oral glucose tolerance tests, insulin). Undiagnosed individuals without prior clinical testing may be recorded as `Diabetes_binary = 0`.
5. **Sampling & Representation Biases:** BRFSS surveys non-institutionalized U.S. adults by telephone. This extract over-represents higher-income (`35.63% >= $75k`), college-educated (`42.31%`), and older adults (`55+`).
6. **Limited Generalizability:** Findings reflect 2014 U.S. BRFSS survey patterns and do not automatically generalize to other countries, healthcare systems, age distributions, or clinical settings without external validation.

---

## 6. Proposed Research Direction (Phase 2 Plan)

### Core Research Question

> *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either feature group independently?"*

### Proposed Experimental Feature Groups

*(Note: This is a **proposed experimental design for Phase 2**, not an established result.)*

1. **Lifestyle-Only Features:** Modifiable behavioral and dietary survey indicators (e.g., `PhysActivity`, `Smoker`, `Fruits`, `Veggies`, `HvyAlcoholConsump`).
2. **Health-Indicator-Only Features:** Clinical/self-reported health and functional status variables (e.g., `HighBP`, `HighChol`, `BMI`, `GenHlth`, `PhysHlth`, `MentHlth`, `DiffWalk`, `Stroke`, `HeartDiseaseorAttack`).
3. **Combined Features:** Integration of lifestyle indicators, health indicators, and demographic/healthcare-access context (`Age`, `Sex`, `Education`, `Income`, `AnyHealthcare`, `NoDocbcCost`, with careful leakage assessment for `CholCheck`).

### Recommended Next Steps for Phase 2
1. **Finalize Feature Group Definitions & Leakage Audit:** Formally justify inclusion/exclusion of post-diagnosis or healthcare-utilization indicators (such as `CholCheck`).
2. **Define a Leakage-Safe Evaluation Protocol:** Establish stratified train/validation/test splits, plus a sensitivity check using deduplicated profiles (`229,474` unique 22-column profiles) to measure how duplicate profiles affect metrics.
3. **Establish Imbalance-Aware Baselines:** Benchmark simple interpretable baselines (with PR-AUC, ROC-AUC, recall, F1, and calibration) before exploring more complex models, ensuring all preprocessing fits strictly inside training folds.

---

## 7. Official Sources & Attribution

- **UCI Machine Learning Repository:** *CDC Diabetes Health Indicators* (Dataset ID `891`), https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators (DOI: https://doi.org/10.24432/C53919)
- **CDC Behavioral Risk Factor Surveillance System (BRFSS):** *2014 Annual Survey Data and Documentation*, https://www.cdc.gov/brfss/annual_data/annual_2014.html
- **Reference Linked in UCI Metadata (`intro_paper`):** Burrows, N. R., Hora, I., Geiss, L. S., Gregg, E. W., & Albright, A. (2017). *Incidence of End-Stage Renal Disease Attributed to Diabetes Among Persons with Diagnosed Diabetes — United States and Puerto Rico, 2000–2014*. Morbidity and Mortality Weekly Report (MMWR), https://www.cdc.gov/mmwr/volumes/66/wr/mm6643a2.htm
- **UCI Variable Metadata:** Retrieved directly via `ucimlrepo.fetch_ucirepo(id=891)` from the UCI API (`https://archive.ics.uci.edu/api/dataset?id=891`).
