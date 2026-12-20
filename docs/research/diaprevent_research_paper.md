# Evaluating Lifestyle and Health Indicators for Cross-Sectional Diabetes-Status Classification Under Leakage-Controlled Evaluation: The DiaPrevent Study

**Author:** DiaPrevent Research Team (University Capstone Project)  
**Repository:** [https://github.com/swikarb69/DiaPrevent](https://github.com/swikarb69/DiaPrevent)  
**Manuscript File:** `docs/research/diaprevent_research_paper.md`  
**Study Status:** Reproducible Experimental Research & Safeguarded Preventive Platform Architecture  

---

## Abstract

Early awareness of diabetes-related risk factors can support preventive lifestyle counseling and timely metabolic screening, yet self-reported public health surveys blend behavioral habits, health-status indicators, healthcare utilization, and socioeconomic context under severe class imbalance and covariate profile multiplicity. This study addresses the primary research question: *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"* Using the official UCI CDC Diabetes Health Indicators dataset (ID `891`, DOI `10.24432/C53919`, `253,680` U.S. adult Behavioral Risk Factor Surveillance System [BRFSS] 2014 respondents, `21` predictors), where `Diabetes_binary = 1` combines prediabetes and diabetes (`13.9333%` prevalence; `6.18 : 1` imbalance), we introduce a Dual-Control deterministic group-aware `70/15/15` evaluation protocol (`177,902` training, `37,911` validation, `37,867` locked test; zero cross-split 21-feature overlap). Across `10` feature-group tracks (`D0`, `A0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2`), `6` zero-overlap reduced-signature sensitivity splits, and a `229,474`-row exact `(X, y)` deduplicated split, we compare pre-specified grids of Logistic Regression, Random Forest, and XGBoost (`57` total runs) selected strictly by validation Precision–Recall AUC (PR-AUC) with validation-frozen thresholds ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$) before single-pass test evaluation.

On the common locked primary test set (`n = 37,867`), combining all `21` predictors (`C = L+H+D`) achieved peak discrimination under XGBoost (`PR-AUC = 0.4383`, 95% CI `[0.4263, 0.4503]`; `ROC-AUC = 0.8311`, 95% CI `[0.8257, 0.8364]`, versus `0.1397` base prevalence). Stratified paired bootstrap tests (`B = 1,000`, `seed = 42`, $m = 24$ Holm–Bonferroni family-wise error control) show that health indicators dominate discrimination (`C vs. A`: `+0.1536` to `+0.1694` PR-AUC, `p_holm = 0.0240`), whereas adding `5` binary lifestyle flags on top of health indicators and demographics (`C vs. B`) yields statistically significant yet practically modest incremental gains in XGBoost (`+0.0038` [`+0.0012, +0.0064`], `p_holm = 0.0360`) and Logistic Regression (`+0.0028` [`+0.0014, +0.0044`], `p_holm = 0.0240`), and is non-significant in Random Forest (`+0.0027`, `p_holm = 0.1000`). Tree ensembles significantly outperform Logistic Regression when health interactions are present (`+0.0200` to `+0.0224` PR-AUC on `B` and `C`, `p_holm = 0.0240`), while test PR-AUC differences between XGBoost and Random Forest are not statistically significant (`p_holm >= 0.2160`). Probability calibration audits across `39` runs demonstrate strong native calibration for unweighted `XGBoost C` (`Brier = 0.0966`, calibration slope `0.9973`, quantile `ECE = 0.0041`) alongside systematic prior-odds probability inflation (`Brier = 0.1809–0.2398`) whenever class weighting is selected on PR-AUC (e.g., `Primary C-S2 XGBoost`, `Brier = 0.1827`). Interventional SHAP analysis reveals consistent top predictors (`GenHlth`, `Age`, `BMI`, `HighBP`, `HighChol`) and explains why lifestyle attribution shrinks from `26.55%` in `A` (`L+D`) to `5.04%` in `C` (`L+H+D`). Because BRFSS records are cross-sectional, self-reported, adult-only (`18+`), and merge prediabetes with diabetes, these models measure cross-sectional status association rather than future diabetes onset, causal risk, or clinical diagnosis, and inform an appropriately gated educational decision-support platform (`DiaPrevent`).

**Keywords:** Diabetes-status classification, CDC BRFSS, Dual-Control group splitting, Precision–Recall AUC, Holm–Bonferroni inference, probability calibration, interventional SHAP, gradient boosting.

---

## 1. Introduction

Diabetes and prediabetes impose a substantial chronic disease burden across adult populations. According to the Centers for Disease Control and Prevention (CDC) *National Diabetes Statistics Report* [1], approximately `40.1` million people in the United States (`12.0%` of the population) live with diabetes—including `11.0` million (`27.6%`) whose condition remains undiagnosed—while an estimated `115.2` million U.S. adults (`over 40%`) meet criteria for prediabetes, with roughly `8 in 10` unaware of their glycemic status. Prevalence rises sharply with age, reaching `28.8%` for total diabetes and `52.1%` (`31.3` million individuals) for prediabetes among adults aged `65` years and older [1]. Early recognition of elevated metabolic risk factors supports timely confirmatory laboratory testing (such as glycated hemoglobin `HbA1c` or fasting plasma glucose) and preventive lifestyle counseling prior to microvascular and macrovascular complications [1], [16].

Public health telephone surveys such as the CDC Behavioral Risk Factor Surveillance System (BRFSS) [3] provide large, low-cost repositories of self-reported behavioral, anthropometric, comorbidity, healthcare-access, and socioeconomic indicators without invasive laboratory sampling [4]. However, applying machine learning directly to cross-sectional survey datasets creates four recurring methodological hazards:

1. **Class Imbalance & Accuracy Illusion:** In the UCI CDC Diabetes Health Indicators extract (`13.93%` positive cases), a trivial all-negative classifier achieves `86.07%` accuracy, requiring Precision–Recall evaluation alongside sensitivity-targeted screening operating points [9].
2. **Confounded Predictor Domains:** Survey questionnaires intermix modifiable lifestyle behaviors (`L`), proximal physiological/health-status markers (`H`), healthcare utilization (`CholCheck`, `AnyHealthcare`), downstream functional burden (`GenHlth`, `DiffWalk`, `PhysHlth`), and socioeconomic demographics (`D`). Without systematic ablation, healthcare contact or post-diagnosis symptom markers can mask or substitute for behavioral signals [4].
3. **Covariate Profile Multiplicity & Naive Split Leakage:** Because survey variables are largely binary or coarsely bucketed, `24,206` rows in the UCI dataset (`9.54%`) are exact 22-column duplicates. Standard random row splitting places `12.99%` of test rows into exact 21-feature overlap with training observations, risking optimistic variance reduction, while naive grouping across reduced feature sets causes component collapse.
4. **Decoupling Discrimination from Probability Calibration:** Imbalance-weighted training (`scale_pos_weight`, `class_weight="balanced"`) can marginally improve ranking metrics such as PR-AUC while severely distorting predicted probabilities via prior-odds shifts [12], creating clinical safety hazards if raw outputs are mistaken for personal disease probabilities.

The DiaPrevent study resolves these methodological gaps through a strictly pre-registered experimental pipeline comparing Logistic Regression [8], Random Forest [6], and XGBoost [7] across `10` domain-structured feature combinations (`D0`–`C-S2`), `3` leakage-controlled split tracks (`primary`, `sensitivity`, `dedup`), multiple-hypothesis-corrected paired inference [10], [11], native calibration auditing [12], and interventional SHAP decomposition [13]–[15].

### Contributions

This study makes four verified, reproducible research contributions:

1. **Direct Empirical Answer to Feature-Group Synergy:** Using paired bootstrap inference (`B = 1,000`) with Holm–Bonferroni family-wise error rate control ($m = 24$), we quantify the asymmetric contribution of combining `5` coarse lifestyle behaviors (`L`) with `12` health indicators (`H`) and `4` demographic variables (`D`), separating large health-indicator dominance (`+0.1536` to `+0.1694` PR-AUC for `C vs. A`) from small statistically detectable behavioral increments (`+0.0028` to `+0.0038` PR-AUC for `C vs. B` in LR/XGB).
2. **Dual-Control Group-Aware Evaluation Protocol:** We formalize and validate an open, deterministic splitting design that preserves identical `37,867`-row test partitions across all `10` primary experiments for valid paired testing while isolating zero-overlap reduced-signature generalization (`6` own-signature sensitivity splits) and duplicate robustness (`229,474`-row `dedup_c` split).
3. **Diagnostic Calibration & Cost-Weighting Audit:** Across `39` native test probability sets, we demonstrate strong calibration of unweighted `XGBoost Primary C` (`ECE_q = 0.0041`, slope `0.9973`, `Brier = 0.0966`) and isolate the exact prior-odds mechanism (`+ln(6.1845) = +1.8220`) explaining why validation PR-AUC selection of class-weighted models induces severe probability inflation (`Brier = 0.1809–0.2398`).
4. **Research-to-Application Safety Translation:** We document how locked Phase 3 artifacts (`XGBoost Primary C`) integrate into the DiaPrevent full-stack platform under SHA-256 verification, strict `18+` and non-diagnosed adult eligibility gates, and non-diagnostic categorical output boundaries.

---

## 2. Related Work

Machine learning classification of survey-based diabetes status has grown substantially alongside public releases of BRFSS and National Health and Nutrition Examination Survey (NHANES) cohorts. Xie et al. [4] analyzed `138,146` cross-sectional respondents from the 2014 CDC BRFSS (`20,467` with type 2 diabetes) across six supervised classifiers—including logistic regression, random forest, decision tree, support vector machine, Gaussian naive Bayes, and neural networks—reporting ROC-AUC values from `0.7182` to `0.7949`. Notably, Xie et al. observed a practical screening trade-off in which a neural network maximized overall ROC-AUC (`0.7949`, specificity `90.2%`) while a decision tree maximized case sensitivity (`51.6%`), and highlighted strong associations with healthcare contact (`checkup < 1 year`, adjusted odds ratio `2.31`, 95% CI `1.86–2.85`) [4]. Our study directly builds on this healthcare-utilization observation by explicitly creating `S1` (`-CholCheck`, `-AnyHealthcare`, `-NoDocbcCost`) sensitivity ablations.

Using laboratory-linked NHANES survey records, Dinh et al. [5] benchmarked tree ensembles and gradient-boosted classifiers (including XGBoost) for both diabetes and prediabetes detection with and without laboratory measurements. Without laboratory assays, XGBoost reached `86.2%` ROC-AUC across `123` diabetes predictors (climbing to `95.7%` with laboratory data), whereas prediabetes detection proved substantially more challenging (`73.7%` non-lab ensemble ROC-AUC vs. `84.4%` with labs) [5]. This contrast underscores why questionnaire-only survey models cannot replace laboratory glycemic testing (`HbA1c` / fasting plasma glucose), particularly when prediabetes and diagnosed diabetes are merged into one binary outcome as in UCI Dataset 891 (`Diabetes_binary`).

Methodologically, evaluation under class imbalance frequently suffers from over-reliance on classification accuracy or ROC-AUC alone. Saito and Rehmsmeier [9] proved both analytically and empirically that Precision–Recall plots and PR-AUC are strictly more informative than ROC curves under skewed prevalence because false-positive denominators remain sensitive to precision dilution. Similarly, Van Calster et al. [12] emphasized that strong rank discrimination does not guarantee clinical usability if predicted probabilities fail calibration-in-the-large or logistic slope diagnostics ("the Achilles heel of predictive analytics"). Finally, Lundberg and Lee [13] and Lundberg et al. [14] established unified additive Shapley explanations (`TreeSHAP`), while Janzing et al. [15] clarified that interventional marginal perturbations quantify how *models* exploit features rather than recovering causal structural equations among correlated covariates. DiaPrevent synthesizes these methodological safeguards into one unified, reproducible benchmark on the complete `253,680`-row UCI BRFSS extract.

---

## 3. Dataset Description & Exploratory Analysis

### 3.1 Official Source, Target Definition & Integrity Verification

All experiments use the official **CDC Diabetes Health Indicators** dataset retrieved programmatically from the UCI Machine Learning Repository (`ucimlrepo.fetch_ucirepo(id=891)`, DOI `10.24432/C53919`, upstream origin CDC BRFSS 2014 adult survey [2], [3], [16]). The raw dataset (`data/raw/diabetes_health_indicators.csv`) contains **`253,680` observations and `22` `int64` columns** (`21` predictors + `1` target), with `0` missing cells (`100%` non-null), `0` out-of-range domain violations, and an immutable verified SHA-256 checksum (`5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`).

The binary outcome `Diabetes_binary` exhibits a **`6.18 : 1`** majority-to-minority imbalance:

- **`Diabetes_binary = 0` (No reported diabetes/prediabetes):** `218,334` rows (`86.0667%`).
- **`Diabetes_binary = 1` (Prediabetes or diabetes):** `35,346` rows (`13.9333%`).

Three target boundary facts govern every interpretation in this paper: (i) `Diabetes_binary = 1` merges prediabetes and diabetes without differentiating Type 1, Type 2, or prior gestational diabetes; (ii) all respondents are adults aged `18+` (`Age = 1` spans `18–24` years), providing zero evidence for pediatric populations; and (iii) predictors and target were collected concurrently, meaning models perform cross-sectional status classification rather than prospective incidence prediction.

### 3.2 Predictor Schema & Exploratory Prevalence Findings

Table 1 summarizes all `21` predictors organized into three domain blocks: **Lifestyle (`L`, `5` variables)**, **Health & Anthropometric Indicators (`H`, `12` variables)**, and **Demographics/Socioeconomic Context (`D`, `4` variables)**, alongside verified Phase 1 univariate properties (`notebooks/01_dataset_exploration.ipynb`, `reports/dataset_profile.md`).

**Table 1.** Complete 21-Predictor Inventory (`CDC Diabetes Health Indicators`, `n = 253,680`).

| Block | Feature | Scale / Type | Valid Bounds | Key Exploratory Statistics & Measurement Caveats |
|---|---|---|---|---|
| **L** | `Smoker` | Binary | `{0, 1}` | Lifetime `>= 100` cigarettes; conflates former quitters & current smokers |
| **L** | `PhysActivity` | Binary | `{0, 1}` | Any leisure physical activity in past 30 days; omits intensity/occupational work (`11.6%` pos rate when `1`) |
| **L** | `Fruits` | Binary | `{0, 1}` | Consume fruit `>= 1` time/day; omits portion size and sugar/juice distinction |
| **L** | `Veggies` | Binary | `{0, 1}` | Consume vegetables `>= 1` time/day; coarse binary frequency cutoff |
| **L** | `HvyAlcoholConsump` | Binary | `{0, 1}` | Heavy drinking (`>14` men / `>7` women per week); **inverse** cross-sectional target rate (`5.84%` vs. `14.42%`, Spearman `rho = -0.0571`), likely post-diagnosis abstention/reporting |
| **H** | `HighBP` | Binary | `{0, 1}` | Ever told blood pressure high; pos rate `24.45%` vs. `6.04%`; `rho = +0.2631` |
| **H** | `HighChol` | Binary | `{0, 1}` | Ever told cholesterol high; pos rate `22.01%` vs. `7.98%`; `rho = +0.2003` |
| **H** | `CholCheck` | Binary | `{0, 1}` | Cholesterol check within past 5 years (`96.27%` overall prevalence); pos rate `14.37%` vs. `2.54%` (care-contact proxy) |
| **H** | `Stroke` | Binary | `{0, 1}` | Ever told had a stroke; pos rate `31.75%` vs. `13.18%` |
| **H** | `HeartDiseaseorAttack` | Binary | `{0, 1}` | Coronary heart disease or myocardial infarction; pos rate `32.97%` vs. `11.95%`; `rho = +0.1773` |
| **H** | `GenHlth` | Ordinal (5) | `1..5` | Self-rated general health (`1` Excellent to `5` Poor); prevalence climbs monotonically `2.52%` (`1`) -> `37.89%` (`5`); top `rho = +0.2877` |
| **H** | `MentHlth` | Count | `0..30` | Days mental health not good (past 30d); `69.25%` zeros; response heaping at `5, 10, 15, 20, 30` |
| **H** | `PhysHlth` | Count | `0..30` | Days physical health not good (past 30d); `63.09%` zeros; response heaping at `5, 10, 15, 20, 30` |
| **H** | `DiffWalk` | Binary | `{0, 1}` | Serious difficulty walking/climbing stairs; pos rate `30.75%` vs. `10.53%`; `rho = +0.2183` |
| **H** | `AnyHealthcare` | Binary | `{0, 1}` | Any health coverage (`insurance` / clinical access proxy) |
| **H** | `NoDocbcCost` | Binary | `{0, 1}` | Needed doctor in past 12m but could not afford cost (access barrier) |
| **H** | `BMI` | Discrete Numeric | `12..98` | Derived from self-reported height/weight; mean `28.38` (`31.94` for `y=1` vs. `27.81` for `y=0`), median `27.0`, skewness `2.12` (`805` rows `>60`, `68` `<15`); `rho = +0.2263` |
| **D** | `Age` | Ordinal (13) | `1..13` | `1` (`18–24`) to `13` (`80+`); prevalence climbs `1.37%` (`1`) to `21.85%` (`11`), `18.48%` (`13`); `rho = +0.1777` |
| **D** | `Sex` | Binary | `{0, 1}` | `0` Female, `1` Male |
| **D** | `Education` | Ordinal (6) | `1..6` | Attainment (`1` Never/K to `6` College `4+` yrs, `42.31%` college graduates) |
| **D** | `Income` | Ordinal (8) | `1..8` | Household income (`1` `< USD 10k` to `8` `>= USD 75k`, `35.63%` in bracket `8`); `26.19%` pos at `2` vs. `7.96%` at `8`; `rho = -0.1633` |

Across all `253,680` records, strong inter-feature Spearman collinearity clusters emerge around socioeconomic attainment (`Income`–`Education`: `+0.4520`), functional health burden (`PhysHlth`–`GenHlth`: `+0.4518`; `DiffWalk`–`GenHlth`: `+0.4228`; `DiffWalk`–`PhysHlth`: `+0.4150`; `Income`–`GenHlth`: `-0.3543`), and age-related hypertension (`Age`–`HighBP`: `+0.3445`). Figure 2 visualizes these stark cross-sectional prevalence gradients.

![Figure 2: Cross-Sectional Target Prevalence Patterns](figures/fig2_dataset_prevalence_overview.png)
*Figure 2 — Cross-sectional prevalence of `Diabetes_binary = 1` across `GenHlth` (`1..5`), adult `Age` brackets (`18–24` to `80+`), and positive binary indicator subsets (`n = 253,680`). All rates reflect survey co-occurrence rather than prospective incidence or causation.*

### 3.3 Profile Multiplicity & Conflicting-Label Floor

Because `18` of `21` predictors are binary or coarse ordinal categories and UCI's `ID` column is a sequential row index (`0..253,679`) lacking respondent identifiers, identical survey covariate profiles arise frequently (`src/data/duplicates.py`):

- **22-Column `(X, y)` Profiles:** `229,474` unique profiles (`24,206` exact duplicates beyond first occurrence = `9.5419%`), concentrated overwhelmingly (`98.97%`, `23,957 / 24,206`) in the healthier negative class (`y = 0`).
- **21-Feature `X` Profiles:** `227,908` unique covariate vectors (`12,228` repeated vectors spanning `38,000` rows, max multiplicity `59`). Crucially, **`1,566` identical 21-feature profiles** (`5,218` rows: `3,532` labeled `0`, `1,686` labeled `1`) carry contradictory outcome labels, creating an irreducible Bayes conflict floor of `1,640` rows (`0.65%`) that no deterministic classifier using only these `21` survey inputs can resolve. Because distinct individuals can legitimately answer identical survey items identically, repeated profiles cannot be dismissed as data-entry errors, motivating a dedicated deduplicated sensitivity track rather than silent deletion.

---

## 4. Methodology

![Figure 1: DiaPrevent Research Workflow and Dual-Control Pipeline](figures/fig1_dual_control_workflow.png)
*Figure 1 — End-to-end DiaPrevent experimental workflow integrating domain feature partitioning (`L`, `H`, `D`, `S1`, `S2`), Dual-Control leakage-free dataset splitting, validation-only hyperparameter/threshold selection, Holm–Bonferroni statistical testing, calibration auditing, interventional SHAP attribution, and safeguarded application boundaries.*

### 4.1 Domain Feature Partitioning & Sensitivity Exclusions

To isolate behavioral versus health-status predictive contributions while controlling demographic confounding (`src/data/feature_groups.py`), predictors are cleanly partitioned into three disjoint domain blocks (`5 + 12 + 4 = 21`) protected by explicit identifier exclusion (`{row_id, source_row_id, dedup_row_id, group_id, ID}`):

- **Lifestyle (`L`, 5):** `{Smoker, PhysActivity, Fruits, Veggies, HvyAlcoholConsump}`.
- **Health Indicators (`H`, 12):** `{HighBP, HighChol, CholCheck, Stroke, HeartDiseaseorAttack, GenHlth, MentHlth, PhysHlth, DiffWalk, AnyHealthcare, NoDocbcCost, BMI}`. Note that `BMI` is assigned to `H` alongside hypertension and dyslipidemia rather than `L` because body mass reflects multi-factorial physiological state rather than a purely voluntary daily survey action.
- **Demographics (`D`, 4):** `{Age, Sex, Education, Income}`.

Two pre-registered sensitivity exclusions probe potential diagnostic-contact and downstream-symptom mediation:

1. **`S1` (Healthcare-Utilization Exclusion):** Removes `S1_HEALTHCARE_DROP = {CholCheck, AnyHealthcare, NoDocbcCost}` (`H_S1` = `9` features), testing sensitivity to clinical-access proxies that increase diagnostic detection probability [4].
2. **`S2` (Downstream-Burden Exclusion):** Additionally removes `{GenHlth, DiffWalk, PhysHlth}` (`6` features dropped; `H_S2` = `6` features: `HighBP`, `HighChol`, `Stroke`, `HeartDiseaseorAttack`, `BMI`, `MentHlth`), isolating cardiometabolic comorbidities from potentially post-diagnosis perceived general health and mobility limitation.

Combining these blocks yields `10` pre-registered experimental configurations (`D0`, `A0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2`) summarized in Table 2.

### 4.2 Dual-Control Group-Aware Splitting Methodology

A pre-implementation leakage audit demonstrated that naive `70/15/15` row-level stratified splitting leaks `12.99%` of test observations (`4,943 / 38,052`) as exact 21-feature matches in training (`12.14%` exact 22-column copies). Conversely, attempting connected-component grouping simultaneously across reduced-feature experiments (`<21` predictors) merges `99%–100%` of the cohort into a giant connected component due to coarse categorical collisions.

Phase 2 therefore established and verified the **Dual-Control Splitting Methodology** (`assign_group_stratified_split` in `src/data/splitting.py`, `seed = 42`):

1. Records are grouped by exact tuple equality on the grouping feature signature, recording group cardinality $n$ and positive count $\text{pos}$.
2. Unique signatures are stratified by `(label_type, size_bin)`, where `label_type` distinguishes pure negative (`0`), pure positive (`1`), and mixed-label (`2`) groups, and `size_bin` bins group cardinalities over `(0, 1, 2, 5, 10, max+1]`.
3. Within each deterministically sorted stratum, group indices are permuted using `np.random.default_rng(42)` and assigned modulo-`20` buckets: `<14` $\to$ `train` (`70%`), `14–16` $\to$ `val` (`15%`), `17–19` $\to$ `test` (`15%`).

This generates three complementary split tracks (Table 2):

- **Primary Benchmark (`primary_c`):** Grouped on all `21` predictors (`227,908` groups), guaranteeing `0` cross-split 21-feature profile overlap while locking **identical** `train`/`val`/`test` row partitions (`177,902 / 37,911 / 37,867`) across all `10` primary experiments to enable exact paired statistical tests.
- **Own-Signature Sensitivity (`mode="sensitivity"`):** Six separate splits (`A`, `B`, `B-S1`, `C-S1`, `B-S2`, `C-S2`) each grouped strictly on their own reduced feature key (`0` reduced-signature cross-split overlap), testing generalization to unseen reduced covariate combinations (e.g., countering the `97.40%` `A`-signature overlap inherent under `primary_c`). Because `sens_A` (`9` features) collapses into `17,820` signatures (`7,971` mixed groups covering `218,998` rows, max group `1,854`), a 50-seed protocol audit verified that only `9/50` (`18%`) random seeds satisfy `±0.5` pp prevalence and `±1.0%` size tolerances simultaneously; therefore `sens_A` operates under an explicitly documented `±0.75` pp / `±2.5%` tolerance (`seed = 42` yields `val` positivity `13.369%`, `-0.564` pp, beating the 50-seed median without seed shopping). Unadjusted baselines `A0` (`32` cells) and `D0` (`1,128` cells) remain exclusively on `primary_c`.
- **Exact `(X, y)` Deduplication (`dedup_c`):** Deduplicates to `229,474` unique 22-column rows (`15.29%` positive prevalence; preserving the `1,566` conflicting-label pairs) grouped on all `21` predictors (`A`, `B`, `C`), testing sensitivity to survey multiplicity.

**Table 2.** Approved Experimental Tracks & Dual-Control Partition Sizes (`seed = 42`).

| Track / Split Key | Formula (# Feats) | Total Rows (Unique Grps) | Train Rows (Pos %) | Val Rows (Pos %) | Test Rows (Pos %) | Cross-Split Sig Overlap |
|---|---|---:|---|---|---|---:|
| **`primary_c` (`D0`–`C-S2`)** | `21`-feat key (`4`–`21` preds) | `253,680` (`227,908`) | `177,902` (`13.9189%`) | `37,911` (`13.9616%`) | `37,867` (`13.9726%`) | `0` (21-feat) |
| **`dedup_c` (`A`, `B`, `C`)** | `21`-feat key on unique `(X, y)` | `229,474` (`227,908`) | `160,642` (`15.2967%`) | `34,416` (`15.2894%`) | `34,416` (`15.2894%`) | `0` (21-feat) |
| **`sens_A`** | `L + D` (`9`) | `253,680` (`17,820`) | `173,111` (`14.137%`) | `41,259` (`13.369%`) | `39,310` (`13.630%`) | `0` (`9`-feat) |
| **`sens_B`** | `H + D` (`16`) | `253,680` (`193,706`) | `177,917` (`13.917%`) | `37,810` (`13.965%`) | `37,953` (`13.978%`) | `0` (`16`-feat) |
| **`sens_B_S1`** | `H_S1 + D` (`13`) | `253,680` (`186,804`) | `178,092` (`13.915%`) | `37,840` (`13.943%`) | `37,748` (`14.009%`) | `0` (`13`-feat) |
| **`sens_C_S1`** | `L + H_S1 + D` (`18`) | `253,680` (`225,055`) | `177,855` (`13.927%`) | `37,926` (`13.940%`) | `37,899` (`13.956%`) | `0` (`18`-feat) |
| **`sens_B_S2`** | `H_S2 + D` (`10`) | `253,680` (`118,303`) | `177,724` (`13.959%`) | `38,461` (`13.705%`) | `37,495` (`14.047%`) | `0` (`10`-feat) |
| **`sens_C_S2`** | `L + H_S2 + D` (`15`) | `253,680` (`189,041`) | `177,359` (`13.964%`) | `38,325` (`13.774%`) | `37,996` (`13.951%`) | `0` (`15`-feat) |

---

## 5. Experimental Setup

### 5.1 Model Families, Preprocessing & Pre-Specified Grids

All preprocessing factories (`src/data/preprocessing.py`) sit inside `sklearn.pipeline.Pipeline([('preprocessor', ...), ('model', ...)])` and fit **exclusively on `train`** splits with no synthetic oversampling (SMOTE) or test inspection:

- **Linear Pipeline (`build_linear_preprocessor`, Logistic Regression):** Retains binary `{0, 1}` variables after `most_frequent` imputation, expands ordinal codes (`GenHlth`, `Age`, `Education`, `Income`) via fixed-category `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` (`49` total columns in `C`, `36` in `B`, `31` in `A`) to avoid false equal-interval assumptions, and standardizes `BMI`, `MentHlth`, and `PhysHlth` via median imputation plus `StandardScaler`.
- **Tree Pipeline (`build_tree_preprocessor`, Random Forest & XGBoost):** Preserves `{0, 1}` binaries, native ordered integers (`1..K`), and unscaled numericals (`21` columns in `C`).

Each family evaluates an `8`-configuration pre-specified grid (`57` total experiments = `19` tracks × `3` families) using Python `3.11.15`, `scikit-learn 1.9.1`, `xgboost 3.2.0`, `shap 0.51.0`, `numpy 2.4.6`, `pandas 3.1.2`, and `scipy 1.17.1` (`random_state = 42`), summarized in Table 3.

**Table 3.** Pre-Specified Hyperparameter Grids (`8` Configs per Model Family, `seed = 42`).

| Model Family | Module | Fixed Settings | Pre-Specified Grid Factors (`2×2×2` / `4×2`) | Imbalance Weighting |
|---|---|---|---|---|
| **Logistic Regression** | `src/models/logistic_regression.py` | `solver="lbfgs"`, `max_iter=1000` | `C` $\in \{0.01, 0.1, 1.0, 10.0\}$ | `class_weight` $\in \{\text{None}, \text{"balanced"}\}$ |
| **Random Forest** | `src/models/random_forest.py` | `n_estimators=200`, `max_features="sqrt"` | `max_depth` $\in \{10, 16\}$, `min_samples_leaf` $\in \{5, 20\}$ | `class_weight` $\in \{\text{None}, \text{"balanced\_subsample"}\}$ |
| **XGBoost** | `src/models/xgboost.py` | `n_estimators=300`, `subsample=0.8`, `colsample_bytree=0.8`, `eval_metric="aucpr"`, `tree_method="hist"` | `max_depth` $\in \{3, 5\}$, `learning_rate` $\in \{0.05, 0.1\}$ | `scale_pos_weight` $\in \{1.0, n_{\text{neg,train}} / n_{\text{pos,train}}\}$ (`6.184476` primary) |

### 5.2 Validation Selection, Threshold Freezing & Statistical Protocol

To prevent post-hoc overfitting on the locked test split, hyperparameter configurations are ranked strictly by **`val` PR-AUC** (deterministic tie-break cascade: higher `val` ROC-AUC $\to$ lower `val` Brier score $\to$ lower complexity $\to$ unweighted before weighted $\to$ lexicographically largest `config_id`). Two operating cutoffs are then swept over $\tau \in \{0.01, 0.02, \dots, 0.99\}$ solely on validation predictions (`src/evaluation/thresholds.py`):

- **$\tau^*_{\text{F1}}$:** Maximizes validation F1 (tie-break: higher Recall, then larger $\tau$).
- **$\tau^*_{\text{screen}}$:** Maximizes validation Specificity subject to $\text{Recall}_{\text{val}}(\tau) \ge 0.75$ (tie-break: higher Recall, then larger $\tau$). All `57 / 57` runs satisfied validation feasibility (`screen_feasible = True`).

Formal statistical comparison (`src/evaluation/model_comparison.py`) strictly distinguishes paired vs. distinct test cohorts:

1. **Primary Confirmatory Family (`mode="primary"`, `n_test = 37,867`, `32,576` neg / `5,291` pos):** Stratified paired bootstrap resampling (`B = 1,000`, `seed = 42`, identical replicate indices across models) evaluates `24` pre-specified hypotheses (`15` feature-group contrasts: `C vs B`, `C vs A`, `B vs A`, `A vs D0`, `B vs D0` × `3` families; `9` model contrasts: `RF vs LR`, `XGB vs LR`, `XGB vs RF` across `A`, `B`, `C`), with separate $m = 24$ Holm–Bonferroni [10] adjustments ($\alpha = 0.05$) for $\Delta$PR-AUC and $\Delta$ROC-AUC. Continuity-corrected paired McNemar tests [11] evaluate binary decisions at $\tau^*_{\text{F1}}$ and $\tau^*_{\text{screen}}$ ($m = 24$ within policy, $m = 48$ combined), computing exact log-space $p$-values for extreme discordant counts that underflow IEEE 754 `float64`.
2. **Secondary Paired Sensitivity (`mode="primary"`, $m_3 = 18$)** & **Deduplicated Exploratory (`mode="dedup"`, `n = 34,416`, $m_{\text{dedup}} = 9$):** Use identical within-split bootstrap pairing, whereas **Own-Signature Sensitivity (`mode="sensitivity"`)** is reported strictly descriptively without invalid cross-population pairing.
3. **Native Probability Calibration & SHAP (`Step 6`):** Calibration evaluates all `39` non-distinct-test runs (`primary` + `dedup`) on unadjusted probabilities (`calibration_manifest.json`: `"post_hoc_calibration_applied": false`) using Brier Score, Brier Skill Score ($\text{BSS} = 1 - \text{BS} / [\bar{y}(1-\bar{y})]$, climatology `0.120203` primary / `0.129517` dedup), Log Loss, logistic calibration slope & intercept-at-slope-1, and 10-bin uniform/quantile Expected Calibration Error (ECE) [12]. Model behavior is decomposed across `13` validation-selected models via `SHAP 0.51.0` (`n = 100` stratified background from `primary/train.csv`; `n = 1,000` XGB/LR and `n = 250` RF stratified from `primary/test.csv`), summing transformed one-hot indicators per parent feature.

---

## 6. Results

### 6.1 Validation Selection Results (Pre-Test)

Strict pre-test validation ranking on `primary/val` (`n_val = 37,911`, `13.9616%` positive) selected **XGBoost in `9 / 10` primary experiments**, with Logistic Regression narrowly leading unadjusted 5-feature `A0` (`0.1951` vs. `0.1945`), as reported in Table 4.

**Table 4.** Validation-Selected Configurations (`n_val = 37,911`, Ranked Strictly by `val PR-AUC`).

| Exp | Logistic Regression (Config \| PR / ROC / Brier) | Random Forest (Config \| PR / ROC / Brier) | XGBoost (Config \| PR / ROC / Brier) | Val Winner |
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

### 6.2 Primary Benchmark Test Performance (`n_test = 37,867`)

Single-pass evaluation on the locked primary test split (`5,291` positives, `13.9726%` chance baseline) is detailed in Table 5 and illustrated in Figures 3 and 6. Combining all `21` predictors (`C`) under `XGBoost` achieved top ranking discrimination (`PR-AUC = 0.4383 [0.4263, 0.4503]`, `ROC-AUC = 0.8311 [0.8257, 0.8364]`) and highest balanced accuracy (`0.7482`) at the frozen screening cutoff ($\tau^*_{\text{screen}} = 0.16$: recall `0.7501`, specificity `0.7463`, precision `0.3244`), whereas Random Forest `C` reached the highest `F1` (`0.4729` at $\tau^*_{\text{F1}} = 0.23$). By contrast, evaluating unweighted `Primary C` models at a naive `0.50` probability cutoff leaves `83.6%–88.7%` of positive cases undetected (`Recall = 0.1537` LR, `0.1134` RF, `0.1642` XGB), confirming that validation-based threshold calibration is essential under `6.18 : 1` imbalance.

**Table 5.** Primary Benchmark Test Performance (`n_test = 37,867`, 95% Stratified Paired Bootstrap CIs).

| Exp | Model | Test PR-AUC [95% CI] | Test ROC-AUC [95% CI] | Test Brier | $\tau^*_{\text{F1}}$ (`F1`) | $\tau^*_{\text{scr}}$ | Prec | Rec | Spec | Bal Acc |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| `D0` | LR | `0.2486 [0.2419, 0.2572]` | `0.7006 [0.6939, 0.7076]` | `0.1132` | `0.16` (`0.3331`) | `0.13` | `0.2121` | `0.7356` | `0.5563` | `0.6459` |
| `D0` | RF | `0.2531 [0.2460, 0.2623]` | `0.7022 [0.6954, 0.7092]` | `0.2202` | `0.56` (`0.3347`) | `0.49` | `0.2137` | `0.7471` | `0.5534` | `0.6503` |
| `D0` | XGB | `0.2551 [0.2478, 0.2642]` | `0.7045 [0.6978, 0.7114]` | `0.2219` | `0.55` (`0.3384`) | `0.49` | `0.2148` | `0.7430` | `0.5589` | `0.6509` |
| `A0` | LR | `0.1914 [0.1861, 0.1969]` | `0.6187 [0.6108, 0.6267]` | `0.1177` | `0.14` (`0.2860`) | `0.10` | `0.1436` | `0.9820` | `0.0487` | `0.5154` |
| `A0` | RF | `0.1931 [0.1877, 0.1987]` | `0.6185 [0.6103, 0.6267]` | `0.2397` | `0.53` (`0.2856`) | `0.44` | `0.1653` | `0.8055` | `0.3395` | `0.5725` |
| `A0` | XGB | `0.1931 [0.1877, 0.1987]` | `0.6183 [0.6103, 0.6266]` | `0.2398` | `0.53` (`0.2856`) | `0.44` | `0.1654` | `0.8053` | `0.3400` | `0.5727` |
| `B0` | LR | `0.4037 [0.3918, 0.4165]` | `0.8135 [0.8072, 0.8190]` | `0.0997` | `0.20` (`0.4504`) | `0.14` | `0.3037` | `0.7507` | `0.7205` | `0.7356` |
| `B0` | RF | `0.4222 [0.4102, 0.4337]` | `0.8191 [0.8128, 0.8245]` | `0.0985` | `0.24` (`0.4564`) | `0.15` | `0.3066` | `0.7617` | `0.7202` | `0.7409` |
| `B0` | XGB | `0.4225 [0.4106, 0.4342]` | `0.8195 [0.8135, 0.8248]` | `0.0983` | `0.25` (`0.4559`) | `0.15` | `0.3082` | `0.7600` | `0.7230` | `0.7415` |
| `A` | LR | `0.2623 [0.2549, 0.2707]` | `0.7141 [0.7074, 0.7210]` | `0.1122` | `0.17` (`0.3468`) | `0.13` | `0.2209` | `0.7386` | `0.5769` | `0.6577` |
| `A` | RF | `0.2665 [0.2586, 0.2757]` | `0.7175 [0.7107, 0.7245]` | `0.1117` | `0.18` (`0.3502`) | `0.13` | `0.2189` | `0.7566` | `0.5615` | `0.6591` |
| `A` | XGB | `0.2690 [0.2614, 0.2784]` | `0.7192 [0.7123, 0.7260]` | `0.2177` | `0.57` (`0.3525`) | `0.49` | `0.2242` | `0.7396` | `0.5844` | `0.6620` |
| `B` | LR | `0.4131 [0.4019, 0.4266]` | `0.8234 [0.8178, 0.8285]` | `0.0985` | `0.21` (`0.4628`) | `0.15` | `0.3168` | `0.7509` | `0.7369` | `0.7439` |
| `B` | RF | `0.4332 [0.4212, 0.4454]` | `0.8278 [0.8222, 0.8332]` | `0.0972` | `0.24` (`0.4690`) | `0.16` | `0.3170` | `0.7583` | `0.7347` | `0.7465` |
| `B` | XGB | `0.4346 [0.4221, 0.4469]` | `0.8297 [0.8242, 0.8349]` | `0.0969` | `0.24` (`0.4721`) | `0.16` | `0.3216` | `0.7501` | `0.7430` | `0.7466` |
| `C` | LR | `0.4159 [0.4046, 0.4297]` | `0.8248 [0.8193, 0.8301]` | `0.0983` | `0.21` (`0.4633`) | `0.15` | `0.3173` | `0.7507` | `0.7376` | `0.7442` |
| `C` | RF | `0.4359 [0.4236, 0.4481]` | `0.8293 [0.8236, 0.8346]` | `0.0970` | `0.23` (**`0.4729`**) | `0.17` | **`0.3246`** | `0.7411` | **`0.7496`** | `0.7453` |
| **`C`** | **XGB** | **`0.4383 [0.4263, 0.4503]`** | **`0.8311 [0.8257, 0.8364]`** | **`0.0966`** | `0.23` (`0.4702`) | `0.16` | `0.3244` | `0.7501` | `0.7463` | **`0.7482`** |
| `B-S1` | LR | `0.4113 [0.4003, 0.4246]` | `0.8219 [0.8163, 0.8269]` | `0.0987` | `0.21` (`0.4611`) | `0.15` | `0.3166` | `0.7483` | `0.7377` | `0.7430` |
| `B-S1` | RF | `0.4312 [0.4194, 0.4435]` | `0.8266 [0.8209, 0.8320]` | `0.0973` | `0.23` (`0.4682`) | `0.16` | `0.3160` | `0.7560` | `0.7342` | `0.7451` |
| `B-S1` | XGB | `0.4323 [0.4201, 0.4450]` | `0.8280 [0.8226, 0.8333]` | `0.0971` | `0.24` (`0.4704`) | `0.16` | `0.3210` | `0.7475` | `0.7432` | `0.7454` |
| `C-S1` | LR | `0.4140 [0.4027, 0.4276]` | `0.8232 [0.8175, 0.8283]` | `0.0985` | `0.21` (`0.4620`) | `0.15` | `0.3172` | `0.7479` | `0.7385` | `0.7432` |
| `C-S1` | RF | `0.4350 [0.4226, 0.4475]` | `0.8280 [0.8222, 0.8334]` | `0.0971` | `0.24` (`0.4693`) | `0.17` | `0.3258` | `0.7399` | `0.7514` | `0.7456` |
| `C-S1` | XGB | `0.4351 [0.4230, 0.4477]` | `0.8293 [0.8239, 0.8347]` | `0.0968` | `0.23` (`0.4713`) | `0.16` | `0.3230` | `0.7452` | `0.7463` | `0.7458` |
| `B-S2` | LR | `0.3833 [0.3723, 0.3954]` | `0.8030 [0.7968, 0.8091]` | `0.1016` | `0.20` (`0.4388`) | `0.14` | `0.2905` | `0.7535` | `0.7011` | `0.7273` |
| `B-S2` | RF | `0.4002 [0.3885, 0.4114]` | `0.8081 [0.8024, 0.8139]` | `0.1003` | `0.21` (`0.4461`) | `0.15` | `0.2942` | `0.7569` | `0.7051` | `0.7310` |
| `B-S2` | XGB | `0.4013 [0.3892, 0.4128]` | `0.8088 [0.8027, 0.8145]` | `0.1001` | `0.21` (`0.4494`) | `0.15` | `0.3006` | `0.7420` | `0.7196` | `0.7308` |
| `C-S2` | LR | `0.3870 [0.3757, 0.3991]` | `0.8053 [0.7991, 0.8114]` | `0.1012` | `0.19` (`0.4414`) | `0.14` | `0.2924` | `0.7528` | `0.7041` | `0.7284` |
| `C-S2` | RF | `0.4036 [0.3924, 0.4148]` | `0.8096 [0.8034, 0.8152]` | `0.1001` | `0.21` (`0.4495`) | `0.15` | `0.2924` | `0.7579` | `0.7021` | `0.7300` |
| `C-S2` | XGB | `0.4054 [0.3938, 0.4165]` | `0.8112 [0.8051, 0.8170]` | `0.1827` | `0.61` (`0.4502`) | `0.53` | `0.3053` | `0.7403` | `0.7264` | `0.7334` |

![Figure 3: Primary Benchmark Test PR-AUC Comparison](figures/fig3_primary_pr_auc_comparison.png)
*Figure 3 — Primary test Precision–Recall AUC across all `10` feature configurations and `3` model families (`n = 37,867`, 95% stratified paired bootstrap CIs, chance baseline = `0.1397`).*

![Figure 6: Screening Operating Point Trade-off](figures/fig6_screening_recall_specificity.png)
*Figure 6 — Test sensitivity vs. specificity at frozen validation $\tau^*_{\text{screen}}$ cutoffs (`0.75` validation recall line shown; slight out-of-sample drift to `0.740–0.748` reflects normal validation-to-test variance without threshold refitting).*

### 6.3 Confirmatory Paired Statistical Inference ($m = 24$ Bootstrap & McNemar)

Tables 6 and 7 (visualized in Figure 4) report all `24` confirmatory paired bootstrap comparisons and key paired McNemar classification contrasts. Across separate $m = 24$ Holm–Bonferroni families, `19 / 24` PR-AUC comparisons and `24 / 24` ROC-AUC comparisons reached statistical significance ($\alpha = 0.05$):

- **Behavioral Addition (`C vs. B`, `A vs. D0`):** Adding lifestyle (`L`) to demographics (`A vs. D0`) significantly elevates PR-AUC across every architecture (`+0.0133` to `+0.0140`, `p_holm = 0.0240`). Adding `L` onto `H+D` (`C vs. B`) yields small yet statistically significant PR-AUC increases for XGBoost (`+0.0038`, `p_holm = 0.0360`) and Logistic Regression (`+0.0028`, `p_holm = 0.0240`), whereas Random Forest (`+0.0027`, `p_raw = 0.0200`) becomes non-significant after Holm correction (`p_holm = 0.1000`).
- **Health-Indicator Dominance (`C vs. A`, `B vs. A`, `B vs. D0`):** Incorporating health indicators adds `+0.1507` to `+0.1800` PR-AUC (`+0.1094` to `+0.1256` ROC-AUC, all `p_holm = 0.0240`).
- **Model-Family Contrasts:** Random Forest and XGBoost strongly outperform Logistic Regression on `B` and `C` (`+0.0200` to `+0.0224` PR-AUC, `p_holm = 0.0240`), while XGBoost also exceeds LR on `A` (`+0.0067`, `p_holm = 0.0280`). However, **XGBoost versus Random Forest shows no statistically significant PR-AUC difference** on `A`, `B`, or `C` (`+0.0014` to `+0.0026`, `p_holm = 0.2160–0.4540`; McNemar `p_holm = 1.0000 / 0.4376`), despite tiny ROC-AUC margins (`+0.0017` to `+0.0019`, `p_holm = 0.0240`).

**Table 6.** Confirmatory Paired Bootstrap Contrasts (`primary_c`, `n_test = 37,867`, `B = 1,000`, $m = 24$ Holm–Bonferroni).

| # | Family | Contrast | $\Delta\text{PR-AUC}$ [95% CI] | PR $p_{\text{raw}}$ | PR $p_{\text{Holm}}$ | Sig | $\Delta\text{ROC-AUC}$ [95% CI] | ROC $p_{\text{Holm}}$ | Sig |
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

![Figure 4: Confirmatory Paired Bootstrap Contrasts](figures/fig4_paired_bootstrap_differences.png)
*Figure 4 — Stratified paired bootstrap differences ($\Delta\text{PR-AUC}$ and $\Delta\text{ROC-AUC}$ with 95% CIs) across all `24` confirmatory hypotheses (`[*]`: Holm-adjusted $p < 0.05$; `[ns]`: non-significant).*

**Table 7.** Key Paired McNemar Tests at Validation-Frozen Thresholds (`19/24` $\tau^*_{\text{F1}}$, `21/24` $\tau^*_{\text{screen}}$, `40/48` Combined Significant).

| Comparison | Policy (`tau_F1` / `tau_screen`) | `n10` | `n01` | $\chi^2_{\text{cc}}$ | Exact $p_{\text{Holm}}$ ($m=24$) | Exact $p_{\text{Holm}}$ ($m=48$) |
|---|---|---:|---:|---:|---:|---:|
| `LR: C vs B` | `tau_f1` / `tau_scr` | `291` / `347` | `279` / `325` | `0.21` / `0.66` | `1.0000` / `0.8358` | `1.0000` / `1.0000` (NS) |
| `RF: C vs B` | `tau_f1` / `tau_scr` | `396` / `719` | `602` / `324` | `42.11` / `148.84` | `6.04e-10` / `4.05e-33` | `1.38e-09` / `7.47e-33` |
| `XGB: C vs B` | `tau_f1` / `tau_scr` | `425` / `590` | `672` / `484` | `55.16` / `10.27` | `8.87e-13` / `0.0054` | `1.99e-12` / `0.0122` |
| `C vs A` (3 models) | `tau_f1` / `tau_scr` | — | — | `1612.88`–`3341.49` | `<= 1.98e-351` | `<= 3.72e-351` |
| `C: RF vs LR` | `tau_f1` / `tau_scr` | `1202` / `1359` | `812` / `1021` | `75.13` / `47.72` | `4.40e-17` / `4.92e-11` | `9.23e-17` / `8.37e-11` |
| `C: XGB vs LR` | `tau_f1` / `tau_scr` | `1155` / `1230` | `797` / `952` | `65.29` / `35.16` | `5.81e-15` / `2.73e-08` | `1.23e-14` / `4.54e-08` |
| `C: XGB vs RF` | `tau_f1` / `tau_scr` | `638` / `793` | `670` / `853` | `0.73` / `2.11` | `1.0000` / `0.4376` | `1.0000` / `1.0000` (NS) |

### 6.4 Sensitivity Exclusions (`S1`, `S2`), Own-Signature Splits & Deduplication

Secondary sensitivity and duplicate audits confirm that the core ordering ($H \gg L$, tree ensembles $>$ linear baseline, small $C > B$ lifestyle increment) is robust against healthcare-contact leakage, downstream health exclusions, unseen-signature generalization, and exact `(X, y)` duplicate removal (Table 8, Figure 5):

- **Healthcare-Access Exclusion (`S1`, $m_3 = 18$):** Removing `CholCheck`, `AnyHealthcare`, and `NoDocbcCost` reduces `Primary C` PR-AUC by only `+0.0009` to `+0.0032` (`p_holm = 0.0360` LR, `0.3000` NS RF, `0.0480` XGB), while `C-S1 > B-S1` holds (`+0.0026` to `+0.0038`, significant in LR and RF).
- **Downstream-Burden Exclusion (`S2`, $m_3 = 18$):** Dropping `GenHlth`, `DiffWalk`, and `PhysHlth` lowers PR-AUC consistently across all models (`C vs C-S2`: `+0.0289` to `+0.0329`, `p_holm = 0.0180`), yet `C-S2 > B-S2` rises slightly to `+0.0037` (LR, `p_holm = 0.0180`), `+0.0035` (RF, `p_holm = 0.0660` NS), and `+0.0041` (XGB, `p_holm = 0.0480`).
- **Own-Signature Generalization (`mode="sensitivity"`, Descriptive):** Across distinct zero-overlap test cohorts (`37,495–39,310` rows), feature ranking remains identical (`B`: `0.4250–0.4455` and `C-S1`: `0.4155–0.4413` strongly exceed `A`: `0.2685–0.2763`).
- **Deduplicated Track (`dedup_c`, `n_test = 34,416`, `15.29%` Pos):** All `9 / 9` within-split paired exploratory contrasts are Holm-significant (`p_holm = 0.0090`; `XGB C` `0.4392 > B 0.4358 > A 0.2843`), confirming results are not artifacts of repeated healthy survey records.

**Table 8.** Secondary Paired Sensitivity ($m_3 = 18$), Descriptive Own-Signature Sensitivity & Deduplicated ($m_{\text{dedup}} = 9$) Results.

| Analysis Track | Experiment / Contrast | LR PR-AUC | RF PR-AUC | XGB PR-AUC | Methodological Scope & Holm Summary |
|---|---|---:|---:|---:|---|
| Secondary `S1` (`primary_c`) | `C vs C-S1` ($\Delta$) | `+0.0019` (`p=0.036`) | `+0.0009` (`0.300` NS) | `+0.0032` (`p=0.048`) | Identical `37,867` test set ($m_3 = 18$) |
| Secondary `S2` (`primary_c`) | `C vs C-S2` ($\Delta$) | `+0.0289` (`p=0.018`) | `+0.0323` (`p=0.018`) | `+0.0329` (`p=0.018`) | Identical `37,867` test set ($m_3 = 18$) |
| Secondary `S2` (`primary_c`) | `C-S2 vs B-S2` ($\Delta$) | `+0.0037` (`p=0.018`) | `+0.0035` (`0.066` NS) | `+0.0041` (`p=0.048`) | Lifestyle rebound after removing `GenHlth/DiffWalk/PhysHlth` |
| Own-Sig `mode="sensitivity"` | `A` (`n=39,310`) | `0.2685` | `0.2763` | `0.2757` | Descriptive only (zero 9-feat overlap) |
| Own-Sig `mode="sensitivity"` | `B` / `C-S1` / `C-S2` | `0.4250 / 0.4155 / 0.3819` | `0.4455 / 0.4379 / 0.3965` | `0.4454 / 0.4413 / 0.4009` | Descriptive only (distinct test sets) |
| `mode="dedup"` (`n=34,416`) | `A` / `B` / `C` (`C vs B` $\Delta$) | `0.2769 / 0.4136 / 0.4179` (`+0.0043`) | `0.2813 / 0.4305 / 0.4356` (`+0.0051`) | `0.2843 / 0.4358 / 0.4392` (`+0.0033`) | `9/9` paired contrasts `p_holm = 0.0090` |

![Figure 5: Feature-Group Ablation and Own-Signature Sensitivity](figures/fig5_ablation_and_sensitivity.png)
*Figure 5 — Primary test PR-AUC ablation profile (`D0` through `C` with `S1`/`S2` exclusions) alongside descriptive zero-overlap own-signature sensitivity tracks.*

### 6.5 Native Probability Calibration Audit (`39` Runs)

Calibration diagnostics evaluated unadjusted test probabilities across all `39` non-distinct runs (`primary` + `dedup`, Table 9, Figures 7 and 8). On `Primary C`, all three unweighted winners exhibit strong native calibration (`Brier <= 0.0983`, `BSS +0.1826` to `+0.1967`), led cleanly by **`XGBoost Primary C`** (`Mean p = 0.1391` vs. `0.1397` prevalence, `Brier = 0.0966`, `LogLoss = 0.3114`, logistic slope `0.9973`, quantile `ECE = 0.0041`, uniform `ECE = 0.0052`). Random Forest `C` shows mild probability compression (`slope = 1.1297`, quantile `ECE = 0.0104`) typical of regularized leaf bagging (`min_samples_leaf = 20`).

Root-cause investigation of `Primary C-S2 XGBoost` (`Brier = 0.1827`, `BSS = -0.5197`) verified zero software defects and isolated a clean **prior-odds selection artifact**: on validation data, `xgb_d3_lr0.1_balanced` (`scale_pos_weight = 6.184476`) outscored `xgb_d3_lr0.05_unweighted` on PR-AUC by `+0.000461` (`0.405036` vs. `0.404575`), winning selection despite `val Brier = 0.1835` vs. `0.0997`. Because inverse class weighting $w = 6.1845$ translates log-odds by $+\ln(w) = +1.8220$, test slope remained intact (`0.9926`) while intercept-at-slope-1 shifted to `-1.8108`, inflating mean predicted probability to `0.3921`. Across all `39` audited runs, every one of the `8` cost-weighted winners (`XGB D0, A0, A, C-S2, dedup C`; `RF D0, A0, dedup A`) displayed this same intercept offset (`-1.673` to `-1.822`, Brier `0.1809–0.2398`), whereas all `31` unweighted winners remained centered near `intercept ≈ 0` (`BSS +0.0205` to `+0.1967`). Critically, frozen operating thresholds ($\tau^*_{\text{F1}} = 0.61$, $\tau^*_{\text{screen}} = 0.53$ in `C-S2 XGB`) remained unaffected because thresholding took place on the same validation probability scale.

**Table 9.** Calibration Diagnostics on `Primary C` and Prior-Odds Shift on `Primary C-S2` (`n_test = 37,867`, Obs. Prevalence `0.139726`).

| Exp & Model | Selected Config (Weight) | Mean `p` | Brier | BSS vs `0.1202` | LogLoss | Slope | Interc@1 | Unif ECE-10 | Quant ECE-10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`Primary C` XGB** | `xgb_d5_lr0.05_unweighted` (`1.0`) | `0.1391` | **`0.0966`** | **`+0.1967`** | **`0.3114`** | **`0.9973`** | `+0.0061` | **`0.0052`** | **`0.0041`** |
| `Primary C` RF | `rf_d16_leaf20_unweighted` (`None`) | `0.1392` | `0.0970` | `+0.1929` | `0.3134` | `1.1297` | `+0.0053` | `0.0093` | `0.0104` |
| `Primary C` LR | `lr_c0.1_unweighted` (`None`) | `0.1391` | `0.0983` | `+0.1826` | `0.3172` | `1.0114` | `+0.0059` | `0.0073` | `0.0095` |
| `Primary C-S2` RF | `rf_d16_leaf20_unweighted` (`None`) | `0.1391` | `0.1001` | `+0.1677` | `0.3256` | `1.0933` | `+0.0064` | `0.0072` | `0.0085` |
| **`Primary C-S2` XGB** | `xgb_d3_lr0.1_balanced` (`6.1845`) | **`0.3921`** | **`0.1827`** | **`-0.5197`** | `0.5334` | `0.9926` | **`-1.8108`** | **`0.2524`** | **`0.2524`** |

![Figure 7: Primary C Calibration Reliability and Density](figures/fig7_primary_c_reliability.png)
*Figure 7 — Quantile reliability, uniform reliability, and probability density for `Primary C` unweighted winners (`XGBoost` quantile ECE = `0.0041`).*

![Figure 8: Root-Cause Diagnostic of Primary C-S2 Calibration Shift](figures/fig8_cs2_calibration_anomaly.png)
*Figure 8 — Validation PR-AUC vs. Brier selection trade-off and reliability curve offset for `Primary C-S2 XGBoost` (`scale_pos_weight = 6.1845` vs. unweighted).*

---

## 7. Explainability Analysis

### 7.1 Global Consensus & Domain Attribution Redistribution

Interventional SHAP decompositions (`SHAP 0.51.0`, `seed = 42`) satisfied exact additivity across all `13` audited primary models (max parent-feature error `<= 5.48e-6` XGB, `<= 1.67e-8` RF, `<= 1.78e-15` LR). Because XGBoost and Logistic Regression operate on log-odds whereas Random Forest SHAP operates on probability, cross-family interpretation compares normalized percentage attribution shares rather than raw magnitudes (Table 10, Figures 9–11).

Across all three architectures on `Primary C`, the **top five contributing features are identical in membership**—`GenHlth`, `Age`, `BMI`, `HighBP`, and `HighChol`—jointly accounting for **`70.86%`** (XGB), **`73.96%`** (RF), and **`73.32%`** (LR) of total attribution. Non-linear tree ensembles weight `BMI` more heavily (`14.02%` XGB, `16.58%` RF) than Logistic Regression (`10.67%`), reflecting threshold curvature visible in SHAP dependence plots (Figure 11). Critically, tracking domain sums across ablations explains why `C - B` is statistically small: in `A` (`L+D`), `L` carries `26.55%` (XGB) / `27.38%` (RF) / `24.91%` (LR) of attribution led by `PhysActivity` (`11.26%`, `#3`); once health indicators are introduced in `C`, **`L`'s share compresses to `5.04%` (XGB), `4.18%` (RF), and `6.68%` (LR)** as `GenHlth` and `DiffWalk` absorb shared behavioral variance (`PhysActivity`–`GenHlth` `rho = -0.2577`). When `S2` drops `GenHlth`, `DiffWalk`, and `PhysHlth`, `L`'s share nearly doubles to **`9.78%`** (`PhysActivity` rising from `#15` at `0.67%` to `#9` at `3.30%`), directly mirroring the slightly larger `C-S2 - B-S2` PR-AUC gain (`+0.0041`).

Simultaneously, SHAP exposes counter-intuitive survey signals requiring strict non-causal framing: `HvyAlcoholConsump` carries an inverse SHAP relationship (`Spearman(x, SHAP) = -0.3880` in `XGB C`), and `Smoker` flips from positive (`+0.7489` in `XGB A`) to negative (`-0.7370` in `XGB C`, `0.65%` share) upon conditioning on cardiometabolic health indicators—demonstrating reporting bias, post-diagnosis behavior change, and collinearity rather than protective clinical effects.

**Table 10.** Global SHAP Top-5 Rankings & Normalized Domain Attribution Shares (`L`, `H`, `D`).

| Model & Track (Scale) | Top 5 Features (`Share %`) | `L` Share % | `H` Share % | `D` Share % |
|---|---|---:|---:|---:|
| **`XGBoost A`** (`L+D`, log-odds) | `Age` (`36.6%`), `Income` (`20.1%`), `PhysActivity` (`11.3%`), `Sex` (`8.9%`), `Education` (`7.9%`) | **`26.55%`** | — | `73.45%` |
| **`XGBoost B`** (`H+D`, log-odds) | `GenHlth` (`20.5%`), `Age` (`15.4%`), `BMI` (`14.7%`), `HighBP` (`12.8%`), `HighChol` (`10.5%`) | — | `71.28%` | `28.72%` |
| **`XGBoost C`** (`L+H+D`, log-odds) | `GenHlth` (`19.8%`), `Age` (`14.7%`), `BMI` (`14.0%`), `HighBP` (`12.3%`), `HighChol` (`10.1%`) | **`5.04%`** | **`67.77%`** | `27.19%` |
| **`XGBoost C-S1`** (log-odds) | `GenHlth` (`20.4%`), `Age` (`14.9%`), `BMI` (`14.2%`), `HighBP` (`12.6%`), `HighChol` (`10.3%`) | `5.49%` | `67.06%` | `27.45%` |
| **`XGBoost C-S2`** (log-odds) | `BMI` (`18.8%`), `Age` (`17.4%`), `HighBP` (`16.1%`), `HighChol` (`13.6%`), `Income` (`9.6%`) | **`9.78%`** | **`55.11%`** | `35.11%` |
| **`Random Forest C`** (prob.) | `GenHlth` (`18.3%`), `BMI` (`16.6%`), `HighBP` (`16.3%`), `HighChol` (`11.6%`), `Age` (`11.2%`) | **`4.18%`** | **`75.01%`** | `20.82%` |
| **`Logistic Reg. C`** (log-odds) | `GenHlth` (`22.3%`), `Age` (`16.3%`), `HighBP` (`13.7%`), `BMI` (`10.7%`), `HighChol` (`10.4%`) | **`6.68%`** | **`65.25%`** | `28.07%` |

![Figure 9: XGBoost Primary C Global SHAP Beeswarm](figures/fig9_xgb_c_shap_beeswarm.png)
*Figure 9 — Log-odds SHAP beeswarm for `XGBoost Primary C` (`n = 1,000` stratified test records, ordered by `mean(|SHAP|)`).*

![Figure 10: Domain-Block SHAP Share Shifts](figures/fig10_feature_group_shap_shares.png)
*Figure 10 — Normalized attribution share (`%`) across `L`, `H`, and `D` domain blocks comparing model families (`A -> B -> C`) and `S1`/`S2` sensitivity exclusions.*

![Figure 11: XGBoost Primary C SHAP Dependence Plots](figures/fig11_xgb_c_shap_dependence.png)
*Figure 11 — Non-linear SHAP log-odds curvature across `GenHlth`, `BMI`, `Age`, and `HighBP` (`XGBoost Primary C`; statistical usage only).*

### 7.2 Anonymous Local Case Explanations (`Primary C`)

Four median-probability representative observations from the locked test set (`local_selected_observations.csv`, evaluated at `XGBoost C` $\tau^*_{\text{F1}} = 0.23$ and $\tau^*_{\text{screen}} = 0.16$, base log-odds `-2.695`) illustrate local decision mechanics and misclassification pathways (Table 11, Figure 12). Notably, False Negative `row_id=80687` illustrates how favorable subjective health (`GenHlth=2`, `-0.390`) and normal blood pressure (`HighBP=0`, `-0.332`) can suppress model probability below both screening thresholds (`0.1296`) despite obesity (`BMI=36`, `+0.803`), reinforcing why scores below screening cutoffs must never offer clinical false reassurance.

**Table 11.** Representative Anonymous Test Case Explanations (`Primary C`, Frozen `tau_F1 = 0.23`, `tau_screen = 0.16`).

| Outcome (`row_id`, `y_true`) | XGB `p` / RF `p` / LR `p` | Dominant Positive Drivers (XGB Log-Odds) | Dominant Negative Drivers (XGB Log-Odds) |
|---|---|---|---|
| **TP** (`158678`, `y=1`) | `0.4020 / 0.3738 / 0.3855` | `GenHlth=4` (`+0.646`), `Age=12` (`+0.505`), `Income=1` (`+0.349`), `HighBP=1` (`+0.348`), `HeartDisease=1` (`+0.328`), `BMI=31` (`+0.321`) | `HighChol=0` (`-0.188`), `Sex=0` (`-0.085`) |
| **TN** (`30895`, `y=0`) | `0.0395 / 0.0417 / 0.0513` | `HighChol=1` (`+0.318`), `BMI=30` (`+0.244`), `Sex=1` (`+0.137`) | `GenHlth=2` (`-0.344`), `Age=6` (`-0.338`), `HighBP=0` (`-0.252`), `Income=8` (`-0.215`) |
| **FP** (`34325`, `y=0`) | `0.3314 / 0.3708 / 0.4023` | `GenHlth=5` (`+0.916`), `HighBP=1` (`+0.494`), `Education=2` (`+0.458`), `HighChol=1` (`+0.417`), `Age=10` (`+0.306`) | `BMI=19` (`-0.767`), `PhysHlth=30` (`-0.137`) |
| **FN** (`80687`, `y=1`) | `0.1296 / 0.1652 / 0.1374` | `BMI=36` (`+0.803`), `HighChol=1` (`+0.300`), `Age=9` (`+0.193`), `DiffWalk=1` (`+0.177`) | `GenHlth=2` (`-0.390`), `HighBP=0` (`-0.332`), `Sex=0` (`-0.117`) |

![Figure 12: Local SHAP Waterfall Explanations](figures/fig12_local_shap_composite.png)
*Figure 12 — Local `XGBoost Primary C` SHAP waterfalls for anonymous primary test rows `158678` (TP), `30895` (TN), `34325` (FP), and `80687` (FN).*

---

## 8. Discussion & Research-to-Application Translation

### 8.1 Statistical Versus Practical Value of Combined Features

Our findings resolve the research question with clear nuance: **health-status indicators carry nearly the entire discriminative burden (`65%–75%` of SHAP attribution), while coarse self-reported lifestyle flags contribute a real but modest increment once clinical risk factors are known.** Adding `5` lifestyle flags to `H+D` (`C vs. B`) elevates PR-AUC by `+0.0028` to `+0.0038` (statistically detectable in LR and XGBoost due to `n_test = 37,867`, yet failing Holm correction in Random Forest). Mechanistically, this reflects two properties of BRFSS survey data: (1) coarse `0/1` behavioral questions (e.g., whether fruit was eaten at least once daily) fail to capture diet quality, total energy intake, glycemic load, or physical activity intensity; and (2) chronic metabolic outcomes partly express historical lifestyle behaviors through proximal intermediates (`BMI`, `HighBP`, `HighChol`, `GenHlth`), shrinking `L`'s conditional SHAP attribution five-fold when `H` is added. In contrast, tree ensembles yield substantial nonlinear gains over Logistic Regression (`+0.020` to `+0.022` PR-AUC on `B` and `C`), confirming value in modeling curved `BMI`, `Age`, and comorbidity thresholds without requiring manual interaction engineering.

### 8.2 Safeguarded Translation to the DiaPrevent Platform

To ensure academic modeling integrity propagates faithfully into software engineering (`docs/architecture/ml_integration_design.md`, `docs/architecture/security_privacy_and_medical_safety.md`), DiaPrevent deploys the locked unweighted `XGBoost Primary C` pipeline (`model.joblib` SHA-256 `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`) strictly as a **non-diagnostic preventive awareness and educational tool**, enforcing four architectural safeguards:

1. **Strict Eligibility Gate:** Assessment access is blocked (`HTTP 403`) for anyone `<18` years, anyone affirming known diabetes or prediabetes, and anyone marked `'unsure'` (routed instead to status-clarification education); only consented adults (`is_adult = true`, `diabetes_care_status == 'none'`) may run ML inference.
2. **Fail-Closed Bundle Integrity:** Runtime checks SHA-256 digests of the frozen bundle without touching raw training datasets or retraining at runtime (`503` if missing or altered).
3. **Qualified Categorical Presentation:** Results present categorical alignment tiers anchored to frozen validation thresholds ($\tau^*_{\text{screen}} = 0.16$, $\tau^*_{\text{F1}} = 0.23$) rather than raw `predicted_probability` percentages or `"risk scores"`, explicitly noting that `Diabetes_binary = 1` combines prediabetes and diabetes and warning against false reassurance when scores fall below cutoffs.
4. **LLM Coach Minimization & Safety Filters:** Conversational education strips personal identifiers (`email`, names, UUIDs), requires explicit `ai_coach_disclaimer` consent, passes deterministic urgent-symptom red-flag pre-filters, and blocks unauthorized diagnostic or medication-dosing text.

---

## 9. Limitations & Ethical Considerations

Any scholarly or engineering application of these results must respect `15` verified threats to validity established during Phases 1–3:

1. **Cross-Sectional Survey Design:** Predictors and `Diabetes_binary` were sampled concurrently; temporal precedence cannot be inferred.
2. **No Prospective Future-Onset Labels:** Models classify concurrent reported status and **do not** validate longitudinal diabetes incidence prediction.
3. **Merged Binary Target:** `Diabetes_binary = 1` conflates prediabetes and diabetes without distinguishing Type 1, Type 2, or gestational history.
4. **Self-Reported & Undiagnosed Misclassification:** Self-reported `BMI` (`12..98`), zero-inflated/heaped `MentHlth`/`PhysHlth` counts, recall bias, and undiagnosed diabetes misclassified as `0` cap achievable precision.
5. **Adult-Only Scope (`18+`):** Zero validation exists for children, adolescents, or Type 1 diabetes risk screening.
6. **U.S. BRFSS Sampling Skew:** Over-represents college-educated (`42.31%`), higher-income (`35.63% >= USD 75k`), and older (`55+`) U.S. telephone respondents; external international and clinical cohorts require separate validation.
7. **Severe Class Imbalance (`6.18 : 1`):** Limits positive predictive value (`~0.324` at $\tau^*_{\text{screen}}$) even at strong ROC-AUC (`0.8311`).
8. **Absent Respondent Identifiers:** Without persistent person IDs, coincidental covariate collisions cannot be definitively separated from potential repeat survey participants.
9. **Bayes Noise Floor:** `1,566` contradictory 21-feature profiles create a `0.65%` irreducible classification floor.
10. **Multi-Collinearity:** Correlated clusters (`0.30–0.45`) complicate regression coefficient attribution and redistribute tree split credit.
11. **Off-Manifold SHAP Perturbation:** Interventional marginal SHAP evaluates unrealistic feature combinations across correlated variables and reflects model mechanics rather than biological effect size [15].
12. **Non-Causal Inference:** Regression odds, bootstrap differences, and SHAP attributions do not authorize causal intervention claims.
13. **Absence of Laboratory Benchmarks:** No clinical chart review or laboratory `HbA1c` / fasting plasma glucose ground truth accompanies UCI ID `891`.
14. **Calibration Sensitivity:** Cost-weighted winners induce large positive probability distortion (`Brier = 0.1809–0.2398`), and no independent post-hoc Platt or isotonic calibration fit was authorized in Phase 3.
15. **Threshold Generalizability:** Frozen validation cutoffs experience slight out-of-sample recall variance (`0.740–0.748` near `0.75`) and would require recalibration under differing population prevalences.

Ethically, publishing or deploying BRFSS models without adult eligibility gates, uncertainty disclosures, and explicit non-reassurance language risks misdirecting adolescents, falsely reassuring symptomatic high-`BMI` individuals (as demonstrated in FN `row_id=80687`), or encouraging inappropriate self-diagnosis.

---

## 10. Conclusion & Future Work

Evaluating `57` leakage-controlled experiments across Logistic Regression, Random Forest, and XGBoost on `253,680` U.S. adult BRFSS records establishes a clear empirical synthesis: combining lifestyle indicators, health indicators, and demographics (`C = L+H+D`) achieves the highest discrimination (`XGBoost PR-AUC = 0.4383`, `ROC-AUC = 0.8311`, quantile `ECE = 0.0041`), yet improvement over health-plus-demographics (`B = H+D`) is slight (`+0.0038` PR-AUC in XGBoost, `p_holm = 0.0360`) relative to the massive lift from health indicators over lifestyle-plus-demographics (`+0.1693` PR-AUC, `p_holm = 0.0240`). Non-linear tree ensembles significantly outperform linear Logistic Regression when clinical interactions exist (`+0.0200` to `+0.0224` PR-AUC, `p_holm = 0.0240`), while XGBoost and Random Forest perform statistically indistinguishably on PR-AUC (`p_holm >= 0.2160`).

Future work strictly beyond completed Phase 1–5 engineering should pursue: (1) longitudinal prospective cohort validation using incident diabetes outcomes and time-to-event modeling; (2) external multi-country clinical calibration against laboratory `HbA1c` and fasting glucose assays; (3) objective quantitative lifestyle telemetry (accelerometry, sleep duration, dietary recall) beyond binary survey indicators; (4) dedicated post-hoc calibration splits whenever weighted loss functions are desired; and (5) separate clinical governance and dedicated cohorts before considering any pediatric or clinical-triage adaptation.

---

## References

[1] Centers for Disease Control and Prevention (CDC), *National Diabetes Statistics Report*, U.S. Department of Health and Human Services. Available: https://www.cdc.gov/diabetes/php/data-research/index.html

[2] Centers for Disease Control and Prevention (CDC) and A. Teboul, *CDC Diabetes Health Indicators* (Dataset ID 891), UCI Machine Learning Repository, Nov. 3, 2023. DOI: `10.24432/C53919`. Available: https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators

[3] Centers for Disease Control and Prevention (CDC), *Behavioral Risk Factor Surveillance System (BRFSS): 2014 Annual Survey Data and Documentation*, U.S. Department of Health and Human Services, 2015. Available: https://www.cdc.gov/brfss/annual_data/annual_2014.html

[4] Z. Xie, O. Nikolayeva, J. Luo, and D. Li, "Building Risk Prediction Models for Type 2 Diabetes Using Machine Learning Techniques," *Preventing Chronic Disease*, vol. 16, E130, 2019. DOI: `10.5888/pcd16.190109`.

[5] A. Dinh, S. Miertschin, A. Young, and S. D. Mohanty, "A data-driven approach to predicting diabetes and cardiovascular disease with machine learning," *BMC Medical Informatics and Decision Making*, vol. 19, no. 1, Art. 211, 2019. DOI: `10.1186/s12911-019-0918-5`.

[6] L. Breiman, "Random Forests," *Machine Learning*, vol. 45, no. 1, pp. 5–32, 2001. DOI: `10.1023/A:1010933404324`.

[7] T. Chen and C. Guestrin, "XGBoost: A Scalable Tree Boosting System," in *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '16)*, San Francisco, CA, USA, 2016, pp. 785–794. DOI: `10.1145/2939672.2939785`.

[8] F. Pedregosa, G. Varoquaux, A. Gramfort, V. Michel, B. Thirion, O. Grisel, M. Blondel, P. Prettenhofer, R. Weiss, V. Dubourg, J. Vanderplas, A. Passos, D. Cournapeau, M. Brucher, M. Perrot, and É. Duchesnay, "Scikit-learn: Machine Learning in Python," *Journal of Machine Learning Research*, vol. 12, pp. 2825–2830, 2011. Available: https://jmlr.org/papers/v12/pedregosa11a.html

[9] T. Saito and M. Rehmsmeier, "The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets," *PLOS ONE*, vol. 10, no. 3, e0118432, 2015. DOI: `10.1371/journal.pone.0118432`.

[10] S. Holm, "A simple sequentially rejective multiple test procedure," *Scandinavian Journal of Statistics*, vol. 6, no. 2, pp. 65–70, 1979. DOI: `10.2307/4615733`.

[11] Q. McNemar, "Note on the sampling error of the difference between correlated proportions or percentages," *Psychometrika*, vol. 12, no. 2, pp. 153–157, 1947. DOI: `10.1007/BF02295996`.

[12] B. Van Calster, D. J. McLernon, M. van Smeden, L. Wynants, and E. W. Steyerberg, "Calibration: the Achilles heel of predictive analytics," *BMC Medicine*, vol. 17, no. 1, Art. 230, 2019. DOI: `10.1186/s12916-019-1466-7`.

[13] S. M. Lundberg and S.-I. Lee, "A Unified Approach to Interpreting Model Predictions," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 30, 2017, pp. 4765–4774.

[14] S. M. Lundberg, G. Erion, H. Chen, A. DeGrave, J. M. Prutkin, B. Nair, R. Katz, J. Himmelfarb, N. Bansal, and S.-I. Lee, "From local explanations to global understanding with explainable AI for trees," *Nature Machine Intelligence*, vol. 2, no. 1, pp. 56–67, 2020. DOI: `10.1038/s42256-019-0138-9`.

[15] D. Janzing, L. Minorics, and P. Blöbaum, "Feature relevance quantification in explainable AI: A causal problem," in *Proceedings of the 23rd International Conference on Artificial Intelligence and Statistics (AISTATS)*, PMLR vol. 108, 2020, pp. 2907–2916.

[16] N. R. Burrows, I. Hora, L. S. Geiss, E. W. Gregg, and A. Albright, "Incidence of End-Stage Renal Disease Attributed to Diabetes Among Persons with Diagnosed Diabetes — United States and Puerto Rico, 2000–2014," *Morbidity and Mortality Weekly Report (MMWR)*, vol. 66, no. 43, pp. 1165–1170, 2017. Available: https://www.cdc.gov/mmwr/volumes/66/wr/mm6643a2.htm
