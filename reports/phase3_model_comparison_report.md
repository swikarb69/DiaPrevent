# DiaPrevent — Phase 3, Step 5: Model Comparison & Statistical Testing Report

**Project:** DiaPrevent — AI-Assisted Diabetes Risk Assessment and Preventive Health Platform
**Report File:** `reports/phase3_model_comparison_report.md`
**Protocol Reference:** `reports/phase3_modeling_protocol.md` (Section 9)
**Model Families Compared:** Logistic Regression, Random Forest, XGBoost
**Bootstrap Parameters:** Stratified Paired Bootstrap (`B = 1,000`, `seed = 42`)
**Scope Notice:** All analyses evaluate saved test predictions without retraining models, modifying frozen thresholds, or conducting SHAP/feature-importance explanations (reserved for Step 6). The dataset represents cross-sectional self-reported adult (`18+`) survey data where `Diabetes_binary = 1` combines prediabetes and diabetes; results do not establish future diabetes onset, causation, or clinical diagnostic validity.

---

## 1. Pre-Analysis Verification & Data Integrity

Before running any statistical test, `load_and_verify_saved_runs` verified all `57` completed Phase 3 runs (`19` experiments × `3` model families) with zero inconsistencies:

- **Primary Test Set (`mode="primary"`):** `37,867` identical rows across all `30` primary prediction files (`32,576` class `0`, `5,291` class `1`; `13.9726%` positive prevalence; `row_id` SHA-256 `60f228b0...aeafe97`, `y_true` SHA-256 `49ee7658...aaf3f4`).
- **Deduplicated Test Set (`mode="dedup"`):** `34,416` identical rows across all `9` dedup files (`29,154` neg, `5,262` pos; `15.2894%` prevalence).
- **Own-Signature Sensitivity (`mode="sensitivity"`):** Each of the `6` sensitivity splits (`A`: `39,310`; `B`: `37,953`; `B-S1`: `37,748`; `C-S1`: `37,899`; `B-S2`: `37,495`; `C-S2`: `37,996`) matched `data/processed/manifests/sensitivity_splits.csv` row-for-row without cross-population pairing.
- **Input Prediction Verification:** Zero NaN/infinite probabilities, all values in `[0, 1]`, exact binary decision equality with frozen validation thresholds ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$), and exact `< 1e-12` PR-AUC/ROC-AUC reproduction against saved `run_summary.json` files.
- **Saved Model Manifest SHA-256 Inputs:**
  - `logistic_regression`: `563D9189A0B6CB8159010FD97799C5F706578B6D717B8209082BDED40D6C0F4B`
  - `random_forest`: `396BAC5ABCB0F6B453AA205761F12C2A51FBD026E9FEC365CE9E7F6C0134AC50`
  - `xgboost`: `5E91B471BAE7BBA95F0695B8990E201E4AB281C103DD29DD0AC5F1FDA3C19295`

---

## 2. Validation-Based Model Selection (Strictly Pre-Test)

Per Section 8 of `reports/phase3_modeling_protocol.md`, hyperparameter selection, imbalance-weighting choices, and thresholds were locked strictly on **`val`** before evaluating **`test`**:

- **Across Primary Experiments:** **XGBoost** achieved rank #1 on validation PR-AUC in **9 of 10** primary experiments (`D0`, `B0`, `A`, `B`, `C`, `B-S1`, `C-S1`, `B-S2`, `C-S2`), while Logistic Regression led slightly on unadjusted 5-feature lifestyle `A0` (`0.1951` vs. `0.1945`).
- **On Combined Primary Track `C` (`21` features, `n_val = 37,911`):**
  1. **XGBoost (`xgb_d5_lr0.05_unweighted`):** `val PR-AUC = 0.4381`, `val ROC-AUC = 0.8328`, `val Brier = 0.0962`.
  2. **Random Forest (`rf_d16_leaf20_unweighted`):** `val PR-AUC = 0.4313`, `val ROC-AUC = 0.8297`, `val Brier = 0.0970`.
  3. **Logistic Regression (`lr_c0.1_unweighted`):** `val PR-AUC = 0.4155`, `val ROC-AUC = 0.8271`, `val Brier = 0.0979`.

Accordingly, the pre-test validation-selected primary model family is **XGBoost** (with `scale_pos_weight=1.0` unweighted probabilities on `C`). Test-set statistical tests below quantify generalization performance and uncertainty without modifying this pre-test selection or frozen thresholds.

---

## 3. Primary Benchmark Test Performance (`n_test = 37,867`, Stratified 95% CIs)

*(Baseline random-guessing PR-AUC = `0.1397`. All `95%` CIs use stratified paired bootstrap replicates `B = 1,000`, `seed = 42`.)*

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
| `C` | RF | `0.4359 [0.4236, 0.4481]` | `0.8293 [0.8236, 0.8346]` | `0.0970` | `0.23` | `0.4729` | `0.17` | `0.3246` | `0.7411` | `0.7496` | `0.7453` |
| `C` | XGB | `0.4383 [0.4263, 0.4503]` | `0.8311 [0.8257, 0.8364]` | `0.0966` | `0.23` | `0.4702` | `0.16` | `0.3244` | `0.7501` | `0.7463` | `0.7482` |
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

*(Full precision/recall/specificity/confusion matrices for $\tau^*_{\text{F1}}$ and $\tau^*_{\text{screen}}$ are stored in `artifacts/phase3/model_comparison/primary_metrics_with_ci.csv`.)*

---

## 4. Confirmatory Paired Bootstrap Results (`m = 24` Holm-Bonferroni)

All `24` contrasts evaluate identical sampled test indices (`B = 1,000`, `seed = 42`). PR-AUC (`19/24` Holm-significant) and ROC-AUC (`24/24` Holm-significant) use separate $m = 24$ Holm–Bonferroni families.

| # | Family | Comparison | $\Delta\text{PR-AUC}$ [95% CI] | PR $p_{\text{raw}}$ | PR $p_{\text{Holm}}$ | PR Sig | $\Delta\text{ROC-AUC}$ [95% CI] | ROC $p_{\text{Holm}}$ | ROC Sig |
|---:|---|---|---|---:|---:|:---:|---|---:|:---:|
| 1 | `feature` | `LR: C vs B` | `+0.0028 [+0.0014, +0.0044]` | `0.0010` | `0.0240` | Yes | `+0.0014 [+0.0007, +0.0022]` | `0.0240` | Yes |
| 2 | `feature` | `RF: C vs B` | `+0.0027 [+0.0005, +0.0049]` | `0.0200` | `0.1000` | **No** | `+0.0015 [+0.0008, +0.0022]` | `0.0240` | Yes |
| 3 | `feature` | `XGB: C vs B` | `+0.0038 [+0.0012, +0.0064]` | `0.0060` | `0.0360` | Yes | `+0.0014 [+0.0005, +0.0023]` | `0.0240` | Yes |
| 4 | `feature` | `LR: C vs A` | `+0.1536 [+0.1423, +0.1654]` | `0.0010` | `0.0240` | Yes | `+0.1108 [+0.1043, +0.1167]` | `0.0240` | Yes |
| 5 | `feature` | `RF: C vs A` | `+0.1694 [+0.1571, +0.1807]` | `0.0010` | `0.0240` | Yes | `+0.1118 [+0.1053, +0.1178]` | `0.0240` | Yes |
| 6 | `feature` | `XGB: C vs A` | `+0.1693 [+0.1566, +0.1809]` | `0.0010` | `0.0240` | Yes | `+0.1119 [+0.1055, +0.1178]` | `0.0240` | Yes |
| 7 | `feature` | `LR: B vs A` | `+0.1507 [+0.1392, +0.1623]` | `0.0010` | `0.0240` | Yes | `+0.1094 [+0.1025, +0.1155]` | `0.0240` | Yes |
| 8 | `feature` | `RF: B vs A` | `+0.1667 [+0.1543, +0.1781]` | `0.0010` | `0.0240` | Yes | `+0.1103 [+0.1035, +0.1166]` | `0.0240` | Yes |
| 9 | `feature` | `XGB: B vs A` | `+0.1656 [+0.1531, +0.1773]` | `0.0010` | `0.0240` | Yes | `+0.1105 [+0.1040, +0.1166]` | `0.0240` | Yes |
| 10 | `feature` | `LR: A vs D0` | `+0.0137 [+0.0098, +0.0179]` | `0.0010` | `0.0240` | Yes | `+0.0134 [+0.0108, +0.0160]` | `0.0240` | Yes |
| 11 | `feature` | `RF: A vs D0` | `+0.0133 [+0.0083, +0.0185]` | `0.0010` | `0.0240` | Yes | `+0.0153 [+0.0121, +0.0187]` | `0.0240` | Yes |
| 12 | `feature` | `XGB: A vs D0` | `+0.0140 [+0.0095, +0.0186]` | `0.0010` | `0.0240` | Yes | `+0.0147 [+0.0117, +0.0177]` | `0.0240` | Yes |
| 13 | `feature` | `LR: B vs D0` | `+0.1645 [+0.1530, +0.1768]` | `0.0010` | `0.0240` | Yes | `+0.1228 [+0.1162, +0.1291]` | `0.0240` | Yes |
| 14 | `feature` | `RF: B vs D0` | `+0.1800 [+0.1668, +0.1925]` | `0.0010` | `0.0240` | Yes | `+0.1256 [+0.1189, +0.1320]` | `0.0240` | Yes |
| 15 | `feature` | `XGB: B vs D0` | `+0.1795 [+0.1671, +0.1918]` | `0.0010` | `0.0240` | Yes | `+0.1252 [+0.1187, +0.1313]` | `0.0240` | Yes |
| 16 | `model` | `A: RF vs LR` | `+0.0042 [-0.0001, +0.0082]` | `0.0580` | `0.2160` | **No** | `+0.0035 [+0.0015, +0.0056]` | `0.0240` | Yes |
| 17 | `model` | `B: RF vs LR` | `+0.0201 [+0.0132, +0.0261]` | `0.0010` | `0.0240` | Yes | `+0.0044 [+0.0025, +0.0063]` | `0.0240` | Yes |
| 18 | `model` | `C: RF vs LR` | `+0.0200 [+0.0135, +0.0256]` | `0.0010` | `0.0240` | Yes | `+0.0045 [+0.0027, +0.0063]` | `0.0240` | Yes |
| 19 | `model` | `A: XGB vs LR` | `+0.0067 [+0.0026, +0.0108]` | `0.0040` | `0.0280` | Yes | `+0.0051 [+0.0033, +0.0069]` | `0.0240` | Yes |
| 20 | `model` | `B: XGB vs LR` | `+0.0215 [+0.0150, +0.0272]` | `0.0010` | `0.0240` | Yes | `+0.0063 [+0.0046, +0.0080]` | `0.0240` | Yes |
| 21 | `model` | `C: XGB vs LR` | `+0.0224 [+0.0155, +0.0284]` | `0.0010` | `0.0240` | Yes | `+0.0062 [+0.0045, +0.0080]` | `0.0240` | Yes |
| 22 | `model` | `A: XGB vs RF` | `+0.0026 [-0.0001, +0.0050]` | `0.0540` | `0.2160` | **No** | `+0.0017 [+0.0004, +0.0029]` | `0.0240` | Yes |
| 23 | `model` | `B: XGB vs RF` | `+0.0014 [-0.0020, +0.0049]` | `0.4540` | `0.4540` | **No** | `+0.0019 [+0.0006, +0.0031]` | `0.0240` | Yes |
| 24 | `model` | `C: XGB vs RF` | `+0.0024 [-0.0014, +0.0060]` | `0.1760` | `0.3520` | **No** | `+0.0018 [+0.0005, +0.0030]` | `0.0240` | Yes |

### Confirmatory Interpretation

1. **Primary Research Question (`C` vs. `B` and `A`):**
   - Adding lifestyle indicators (`L`) to demographics (`D0 -> A`) yields a consistent, Holm-significant gain (`+0.0133` to `+0.0140` PR-AUC, `p_holm = 0.0240`).
   - Adding lifestyle (`L`) on top of health indicators + demographics (`B -> C`) yields a **statistically significant but modest incremental gain** in Logistic Regression (`+0.0028` PR-AUC, `p_holm = 0.0240`) and XGBoost (`+0.0038` PR-AUC, `p_holm = 0.0360`), and on ROC-AUC across all three families (`+0.0014` to `+0.0015`, `p_holm = 0.0240`), whereas Random Forest's `+0.0027` PR-AUC gain (`p_raw = 0.020`) does not survive `m = 24` Holm adjustment (`p_holm = 0.1000`).
   - Conversely, health indicators (`H`) dominate cross-sectional discrimination (`C vs. A` and `B vs. A`: `+0.1507` to `+0.1694` PR-AUC, `p_holm = 0.0240`).
2. **Model-Family Comparison:**
   - **Tree ensembles vs. Logistic Regression:** Both Random Forest and XGBoost strongly outperform Logistic Regression on `B` and `C` (`+0.0200` to `+0.0224` PR-AUC, `+0.0044` to `+0.0063` ROC-AUC, all `p_holm = 0.0240`), and XGBoost also outperforms LR on lifestyle+demographics `A` (`+0.0067` PR-AUC, `p_holm = 0.0280`).
   - **XGBoost vs. Random Forest:** Although XGBoost achieves higher `val` PR-AUC and statistically higher `test` ROC-AUC (`+0.0017` to `+0.0019`, `p_holm = 0.0240`), **test PR-AUC differences between XGBoost and Random Forest are NOT statistically significant** on `A`, `B`, or `C` (`p_holm = 0.2160`, `0.4540`, `0.3520`).

---

## 5. Paired McNemar Tests (`m = 24` Within Policy, `m = 48` Combined)

All `48` primary McNemar tests had `total_discordant >= 570` (`>= 25`) and used continuity-corrected $\chi^2$. Overall, `19/24` contrasts at $\tau^*_{\text{F1}}$, `21/24` at $\tau^*_{\text{screen}}$, and `40/48` combined were Holm-significant (`p_holm < 0.05`). Selected key rows:

| Comparison | Policy | `n10` (A right, B wrong) | `n01` (A wrong, B right) | $\chi^2_{\text{cc}}$ | $p_{\text{raw}}$ | $p_{\text{Holm}}$ (`m=24`) | $p_{\text{Holm}}$ (`m=48`) |
|---|---|---:|---:|---:|---:|---:|---:|
| `LR: C vs B` | `tau_f1` | `291` | `279` | `0.21` | `0.6450` | `1.0000` (NS) | `1.0000` (NS) |
| `LR: C vs B` | `tau_screen` | `347` | `325` | `0.66` | `0.4179` | `0.8358` (NS) | `1.0000` (NS) |
| `RF: C vs B` | `tau_f1` | `396` | `602` | `42.11` | `8.63e-11` | `6.04e-10` | `1.38e-09` |
| `RF: C vs B` | `tau_screen` | `719` | `324` | `148.84` | `3.11e-34` | `4.05e-33` | `7.47e-33` |
| `XGB: C vs B` | `tau_f1` | `425` | `672` | `55.16` | `1.11e-13` | `8.87e-13` | `1.99e-12` |
| `XGB: C vs B` | `tau_screen` | `590` | `484` | `10.27` | `0.0014` | `0.0054` | `0.0122` |
| `C: RF vs LR` | `tau_f1` | `1202` | `812` | `75.13` | `4.40e-18` | `4.40e-17` | `9.23e-17` |
| `C: RF vs LR` | `tau_screen` | `1359` | `1021` | `47.72` | `4.92e-12` | `4.92e-11` | `8.37e-11` |
| `C: XGB vs LR` | `tau_f1` | `1155` | `797` | `65.29` | `6.46e-16` | `5.81e-15` | `1.23e-14` |
| `C: XGB vs LR` | `tau_screen` | `1230` | `952` | `35.16` | `3.03e-09` | `2.73e-08` | `4.54e-08` |
| `C: XGB vs RF` | `tau_f1` | `638` | `670` | `0.73` | `0.3914` | `1.0000` (NS) | `1.0000` (NS) |
| `C: XGB vs RF` | `tau_screen` | `793` | `853` | `2.11` | `0.1459` | `0.4376` (NS) | `1.0000` (NS) |

*(Note: For `RF`/`XGB` `C vs B` at `tau_f1`, `n01 > n10` because validation cutoffs selected slightly lower thresholds on `C` [`0.23` vs `0.24`], trading slightly lower overall accuracy [`-0.005` to `-0.007`] for higher recall on positive cases [`+0.027` in RF, `+0.016` in XGB]; full `48`-row table is in `primary_mcnemar_m24_m48.csv`.)*

---

## 6. Sensitivity & Deduplication Analyses

### A. Secondary Paired Sensitivity Family (`mode="primary"`, `m_3 = 18`)
Evaluated on identical `37,867` test observations (`secondary_sensitivity_bootstrap_m18.csv`, `13/18` PR-AUC Holm-significant, `18/18` ROC-AUC Holm-significant, `20/36` McNemar significant):
- **Healthcare-utilization exclusion (`S1`: removing `CholCheck`, `AnyHealthcare`, `NoDocbcCost`):** Impact is small (`C vs C-S1` PR-AUC: LR `+0.0019` [`p_holm = 0.036`], RF `+0.0009` [`p_holm = 0.300` NS], XGB `+0.0032` [`p_holm = 0.048`]; `C-S1 vs B-S1`: LR `+0.0026` [`p_holm = 0.018`], RF `+0.0038` [`p_holm = 0.020`], XGB `+0.0029` [`p_holm = 0.064` NS]).
- **Strict downstream exclusion (`S2`: additionally removing `GenHlth`, `DiffWalk`, `PhysHlth`):** Causes highly consistent, Holm-significant drops (`C vs C-S2`: `+0.0289` to `+0.0329` PR-AUC; `B vs B-S2`: `+0.0298` to `+0.0333` PR-AUC; all `6` contrasts `p_holm = 0.0180`). Even under `S2`, `C-S2 > B-S2` holds numerically across all 3 models (`+0.0035` to `+0.0041` PR-AUC, significant in LR & XGB).

### B. Own-Signature Sensitivity (`mode="sensitivity"`, Descriptive Only — Distinct Test Sets)
No paired bootstrap or McNemar tests were performed across distinct sensitivity test populations (`own_signature_sensitivity_ci.csv`, `18` runs):
- Generalizing to completely unseen reduced-feature combinations preserves the same ordering (`B`/`C-S1`/`C-S2` far above `A`; e.g., `C-S1` test PR-AUC [95% CI]: LR `0.4155 [0.4049, 0.4284]`, RF `0.4379 [0.4267, 0.4508]`, XGB `0.4413 [0.4297, 0.4544]`; vs `A`: LR `0.2685`, RF `0.2763`, XGB `0.2757`).

### C. Deduplication Sensitivity (`mode="dedup"`, `n_test = 34,416`, `15.29%` Pos)
Cross-split vs. `primary` is descriptive only; within-`dedup_c` paired exploratory tests (`m_dedup = 9`, `dedup_exploratory_bootstrap_m9.csv`) show **`9/9` PR-AUC and `9/9` ROC-AUC Holm-significant** gains for `C > B` (`LR +0.0043`, `RF +0.0051`, `XGB +0.0033`, all `p_holm = 0.0090`), `C > A` (`+0.1410` to `+0.1548`), and `B > A` (`+0.1367` to `+0.1515`), confirming findings are not artifacts of exact `(X, y)` survey profile multiplicity.

---

## 7. Practical Performance, Screening & Calibration Takeaways

1. **Screening Operating Point ($\tau^*_{\text{screen}}$):** On `primary/C`, frozen screening cutoffs (`LR 0.15`, `RF 0.17`, `XGB 0.16`) achieve test recall of `0.7507` (LR), `0.7411` (RF), and `0.7501` (XGB), with tree models raising specificity by `~+0.9` to `+1.2` percentage points (`0.7463–0.7496` vs. `0.7376` in LR) and balanced accuracy reaching `0.7482` (XGB) vs. `0.7442` (LR). At `0.324` positive predictive value (`~2.3×` the `0.1397` base rate), roughly `1 in 3` flagged respondents reports prediabetes or diabetes.
2. **Probability Calibration:** Selecting cost-weighted configs (`balanced_subsample` / `train_ratio`) on validation PR-AUC degrades Brier score (`0.18–0.24` vs. `0.097–0.112` unweighted) by inflating predicted probabilities above true survey prevalence. Whenever unweighted training won (`C`, `B`, `B-S1`, `C-S1`, `B0`), XGBoost (`0.0966` on `C`) and Random Forest (`0.0970`) maintained slightly lower Brier scores than Logistic Regression (`0.0983`). Detailed reliability/calibration inspection is deferred to Step 6.
3. **Reproducibility Artifacts (`artifacts/phase3/model_comparison/`, gitignored):** `comparison_manifest.json`, `alignment_manifest.json`, `10` summary/test CSV tables, and `6` reproducible PNG charts under `figures/`:
   - `fig1_primary_pr_auc_comparison.png`, `fig2_primary_roc_auc_comparison.png`, `fig3_paired_bootstrap_differences.png`, `fig4_feature_group_ablation_and_sensitivity.png`, `fig5_screening_recall_specificity.png`, `fig6_calibration_brier_and_reliability.png`.
4. **Reproduce Commands:**
   ```powershell
   python -m src.evaluation.model_comparison
   pytest -v
   ```
