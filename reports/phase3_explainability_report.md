# DiaPrevent — Phase 3 Step 6: SHAP Explainability Report

**Experiment Phase:** Phase 3, Step 6 — Model Explainability  
**Protocol Authority:** `reports/phase3_modeling_protocol.md`  
**Generated Artifacts:** `artifacts/phase3/explainability/`  
**Evaluation Basis:** Existing saved Phase 3 pipelines (`model.joblib`) with **no model retraining**, **no modification of saved models or splits**, and **validation-selected configurations only**.

> **Important Research & Methodological Disclaimers:**  
> 1. **Cross-Sectional Survey Associations Only:** The UCI/CDC BRFSS 2015 Diabetes Health Indicators dataset captures cross-sectional, self-reported adult health status (`Diabetes_binary = 1` combines prediabetes and diabetes). SHAP attributions explain **how each trained model uses associations present in this dataset**; they do **not** establish biological causation, temporal precedence, future diabetes onset, or clinical utility.  
> 2. **Anonymous Research Records:** All local case explanations refer strictly to anonymous `row_id` entries from the locked primary test partition.  
> 3. **Cross-Scale Comparability Limit:** XGBoost and Logistic Regression are explained on their **log-odds** (`margin` / `decision_function`) output scales, whereas Random Forest is explained on the **probability** (`class = 1`) scale. Raw `mean(|SHAP|)` magnitudes MUST NOT be compared directly across log-odds and probability scales; compare relative **feature rankings** and **percentage shares** (`share_pct`) across families instead.

---

## 1. Reproducible SHAP Experimental Design

Thirteen primary-split models selected strictly via validation PR-AUC were explained (`explainability_manifest.json`, SHAP `0.51.0`, seed `42`):

| Model Family | Primary Experiments Covered | Exact Explainer & Perturbation | Output Scale | Background Sample (`primary/train.csv`) | Test Explain Sample (`primary/test.csv`) | Max Parent Additivity Error |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: |
| **XGBoost** (`n = 7`) | `A, B, C, B-S1, C-S1, B-S2, C-S2` | `shap.TreeExplainer(interventional, model_output='raw')` | Log-odds (`margin`) | `n = 100` stratified (`sha256: b56ab3af...`) | `n = 1,000` stratified (`sha256: 34b89a0b...`) | `2.12e-6` to `5.48e-6` |
| **Random Forest** (`n = 3`) | `A, B, C` | `shap.TreeExplainer(interventional, model_output='probability', class=1)` | Class-1 probability | `n = 100` stratified (`sha256: b56ab3af...`) | `n = 250` stratified (`sha256: 5452497c...`) | `5.66e-9` to `1.67e-8` |
| **Logistic Regression** (`n = 3`) | `A, B, C` | `shap.LinearExplainer(shap.maskers.Independent)` | Log-odds (`decision_function`) | `n = 100` stratified (`sha256: b56ab3af...`) | `n = 1,000` stratified (`sha256: 34b89a0b...`) | `8.88e-16` to `1.78e-15` |

### Exact Feature Mapping & Additivity Verification
- **Tree Models (`XGBoost`, `Random Forest`):** Use `build_tree_preprocessor` preserving exact 1-to-1 correspondence with the research features (`21` parent features in `C`).
- **Linear Model (`Logistic Regression`):** Uses `build_linear_preprocessor`, expanding `Age`, `Education`, `Income`, and `GenHlth` via `OneHotEncoder` (`49` transformed columns in `C`, `36` in `B`, `31` in `A`). Transformed-level SHAP values are saved in `lr_transformed_feature_importance.csv` AND cleanly summed per parent variable into `global_feature_importance.csv`, preserving exact additivity (`base_value + sum(parent_shap) == decision_function` within `<= 1.78e-15`).
- **Base Value Note on Weighted Models:** Because `XGBoost A` (`xgb_d3_lr0.1_balanced`, base `-0.2673`) and `XGBoost C-S2` (`xgb_d3_lr0.1_balanced`, base `-0.7552`) were trained with `scale_pos_weight = 6.1845`, their interventional baseline log-odds are shifted upward compared with unweighted XGBoost models (`base ≈ -2.52` to `-2.72`).

---

## 2. Global Feature Importance & Cross-Model Consensus (`Primary C`)

Across all three model families on the complete `21`-feature `Primary C` benchmark, the **top five contributing features are identical in membership** (`GenHlth`, `Age`, `BMI`, `HighBP`, `HighChol`), consistently led by `GenHlth` (`#1`) and accounting for roughly `70%–73%` of total mean absolute SHAP attribution:

| Feature (Group) | XGB `C` Rank (Mean `\|SHAP\|`, Share %) | RF `C` Rank (Mean `\|SHAP\|`, Share %) | LR `C` Rank (Mean `\|SHAP\|`, Share %) | Spearman(`Feature`, `SHAP`) in XGB `C` |
| :--- | :---: | :---: | :---: | :---: |
| **`GenHlth`** (`H`) | **#1** (`0.5626`, `19.75%`) | **#1** (`0.0397`, `18.29%`) | **#1** (`0.5611`, `22.26%`) | `+0.9604` |
| **`Age`** (`D`) | **#2** (`0.4185`, `14.69%`) | #5 (`0.0243`, `11.23%`) | **#2** (`0.4099`, `16.26%`) | `+0.9408` |
| **`BMI`** (`H`) | **#3** (`0.3993`, `14.02%`) | **#2** (`0.0359`, `16.58%`) | #4 (`0.2690`, `10.67%`) | `+0.9891` |
| **`HighBP`** (`H`) | #4 (`0.3506`, `12.31%`) | **#3** (`0.0353`, `16.28%`) | **#3** (`0.3457`, `13.71%`) | `+0.8567` |
| **`HighChol`** (`H`) | #5 (`0.2874`, `10.09%`) | #4 (`0.0251`, `11.58%`) | #5 (`0.2626`, `10.42%`) | `+0.8604` |
| **`Income`** (`D`) | #6 (`0.1626`, `5.71%`) | #6 (`0.0107`, `4.93%`) | #7 (`0.1296`, `5.14%`) | `-0.9584` |
| **`Sex`** (`D`) | #7 (`0.1428`, `5.01%`) | #9 (`0.0070`, `3.23%`) | #6 (`0.1323`, `5.25%`) | `+0.8596` |
| **`MentHlth`** (`H`) | #8 (`0.0855`, `3.00%`) | #10 (`0.0042`, `1.96%`) | #16 (`0.0222`, `0.88%`) | `-0.8081` |
| **`HvyAlcoholConsump`** (`L`) | #9 (`0.0732`, `2.57%`) | #13 (`0.0030`, `1.37%`) | #8 (`0.0971`, `3.85%`) | `-0.3880` |
| **`HeartDiseaseorAttack`** (`H`) | #10 (`0.0671`, `2.36%`) | #7 (`0.0086`, `3.98%`) | #11 (`0.0444`, `1.76%`) | `+0.5173` |
| **`DiffWalk`** (`H`) | #11 (`0.0646`, `2.27%`) | #8 (`0.0086`, `3.98%`) | #10 (`0.0475`, `1.89%`) | `+0.6753` |
| **`CholCheck`** (`H`) | #12 (`0.0539`, `1.89%`) | #18 (`0.0011`, `0.49%`) | #9 (`0.0490`, `1.94%`) | `+0.9997` |
| **`Education`** (`D`) | #13 (`0.0508`, `1.78%`) | #11 (`0.0031`, `1.43%`) | #12 (`0.0360`, `1.43%`) | `-0.7426` |
| **`PhysHlth`** (`H`) | #14 (`0.0325`, `1.14%`) | #12 (`0.0030`, `1.38%`) | #15 (`0.0233`, `0.93%`) | `+0.4052` |
| **`PhysActivity`** (`L`) | #15 (`0.0191`, `0.67%`) | #14 (`0.0024`, `1.11%`) | #13 (`0.0242`, `0.96%`) | `-0.7448` |
| **`Smoker`** (`L`) | #16 (`0.0186`, `0.65%`) | #16 (`0.0012`, `0.54%`) | #14 (`0.0234`, `0.93%`) | `-0.7370` |
| **`Veggies`** (`L`) | #17 (`0.0179`, `0.63%`) | #15 (`0.0014`, `0.63%`) | #17 (`0.0141`, `0.56%`) | `-0.6342` |
| **`Stroke`** (`H`) | #18 (`0.0172`, `0.60%`) | #19 (`0.0006`, `0.27%`) | #18 (`0.0106`, `0.42%`) | `+0.3739` |
| **`Fruits`** (`L`) | #19 (`0.0147`, `0.52%`) | #17 (`0.0011`, `0.52%`) | #19 (`0.0095`, `0.38%`) | `-0.5068` |
| **`AnyHealthcare`** (`H`) | #20 (`0.0053`, `0.19%`) | #20 (`0.0003`, `0.13%`) | #20 (`0.0093`, `0.37%`) | `+0.2105` |
| **`NoDocbcCost`** (`H`) | #21 (`0.0046`, `0.16%`) | #21 (`0.0002`, `0.09%`) | #21 (`0.0002`, `0.01%`) | `+0.3168` |

### Key Global Observations
1. **Non-linear vs Linear BMI Attribution:** XGBoost (`14.02%`) and Random Forest (`16.58%`) assign substantially greater attribution share to `BMI` than Logistic Regression (`10.67%`), capturing threshold/non-linear curvature in `BMI` (`exp_fig4_xgb_c_dependence.png`).
2. **Logistic Regression Transformed Indicators (`lr_transformed_feature_importance.csv`):** Preserving one-hot levels reveals that `GenHlth_1` (`Excellent`, `mean |SHAP| = 0.4820`, `10.80%` of transformed sum) and `GenHlth_2` (`Very good`, `0.4050`, `9.08%`) dominate over `GenHlth_4/5`, while `Age_2` (`0.1333`), `Age_10` (`0.1149`), `Education_6` (`0.2560`), and `Income_8` (`0.2577`) are the largest demographic indicator terms.
3. **Counter-intuitive Survey Signals Require Non-causal Interpretation:**
   - **`HvyAlcoholConsump` (`L`)** exhibits a negative feature-vs-SHAP association (`Spearman = -0.3880` in XGB `C`, `-1.0` in LR `C`), consistent with BRFSS cross-sectional self-reporting (e.g., individuals already diagnosed with diabetes/prediabetes altering alcohol consumption or reporting lower current heavy drinking) — **not** a protective health recommendation.
   - **`MentHlth` (`H`)** shows `Spearman = -0.8081` in XGB `C` (`3.00%` share) vs weaker `0.88%` in LR `C`, whereas `PhysHlth` is positively associated in tree models (`+0.4052`) but slightly negative in LR (`-1.0` raw slope when conditioned on `GenHlth` and `DiffWalk`).
   - **`Smoker` (`L`)** flips sign when conditioning on health indicators (`Spearman = +0.7489` in XGB `A` vs `-0.7370` in XGB `C`, though contributing only `0.65%` share in `C`), illustrating collinearity and collider/conditioning shifts when downstream health indicators are added.

---

## 3. Feature-Group Attribution (`L`, `H`, `D`) & Why `C - B` Is Small

Summing `mean(|SHAP|)` by domain group (`feature_group_shap_summary.csv`) directly explains Step 5's core research finding (`C` improves greatly over `A`, yet adds only `+0.0046` PR-AUC over `B`):

| Model Family | Experiment | `L` (5 feats) Share % | `H` (12 feats / 9 S1 / 6 S2) Share % | `D` (4 feats) Share % | Total Mean `\|SHAP\|` Sum |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **XGBoost** | `Primary A` (`L+D`) | `26.55%` | — | `73.45%` | `1.6330` (log-odds) |
| **XGBoost** | `Primary B` (`H+D`) | — | `71.28%` | `28.72%` | `2.7036` (log-odds) |
| **XGBoost** | `Primary C` (`L+H+D`) | **`5.04%`** | **`67.77%`** | `27.19%` | `2.8489` (log-odds) |
| **XGBoost** | `Primary C-S1` | `5.49%` | `67.06%` | `27.45%` | `2.7735` (log-odds) |
| **XGBoost** | `Primary C-S2` | **`9.78%`** | **`55.11%`** | **`35.11%`** | `2.5246` (log-odds) |
| **Random Forest** | `Primary A` (`L+D`) | `27.38%` | — | `72.62%` | `0.1531` (prob) |
| **Random Forest** | `Primary B` (`H+D`) | — | `77.30%` | `22.70%` | `0.2150` (prob) |
| **Random Forest** | `Primary C` (`L+H+D`) | **`4.18%`** | **`75.01%`** | `20.82%` | `0.2168` (prob) |
| **Logistic Reg.** | `Primary A` (`L+D`) | `24.91%` | — | `75.09%` | `1.5735` (log-odds) |
| **Logistic Reg.** | `Primary B` (`H+D`) | — | `69.82%` | `30.18%` | `2.3895` (log-odds) |
| **Logistic Reg.** | `Primary C` (`L+H+D`) | **`6.68%`** | **`65.25%`** | `28.07%` | `2.5209` (log-odds) |

### Scientific Interpretation of Group Shifts
1. **In `A` (`L+D`), Demographics Carry Nearly Three-Quarters of Attribution:** `Age` (`36.56%` XGB `A`, `30.99%` RF `A`, `37.77%` LR `A`) and `Income` (`20.10%` XGB `A`, `23.94%` RF `A`, `19.62%` LR `A`) dominate, while `PhysActivity` leads the `L` block (`11.26%` XGB `A`, `14.36%` RF `A`, `11.09%` LR `A`).
2. **Adding Health Indicators (`A -> C`) Absorbs Most Behavioral Share:** In `C`, `L`'s total share drops from `26.55%` to `5.04%` (XGB), `27.38%` to `4.18%` (RF), and `24.91%` to `6.68%` (LR), with `PhysActivity` dropping from `11.26%` in `XGB A` (`#3`) to `0.67%` in `XGB C` (`#15`).
3. **Sensitivity Exclusions (`S1`, `S2`) Confirm Downstream Mediation/Overlap (`XGBoost`):**
   - **Healthcare Exclusion (`C -> C-S1`):** Dropping `CholCheck`, `AnyHealthcare`, and `NoDocbcCost` minimally changes group shares (`H`: `67.77% -> 67.06%`, `L`: `5.04% -> 5.49%`), matching Step 5's tiny PR-AUC change.
   - **Downstream Symptom Exclusion (`C -> C-S2`):** Dropping `GenHlth`, `DiffWalk`, and `PhysHlth` causes `H` share to fall to `55.11%`, elevates `BMI` (`18.77%`, `#1`), `Age` (`17.43%`, `#2`), `HighBP` (`16.13%`, `#3`), and `HighChol` (`13.64%`, `#4`), increases `D` share to `35.11%`, and **nearly doubles `L`'s share from `5.04%` to `9.78%`** (led by `PhysActivity` rebounding from `0.67%` to `3.30%`, `#9`).

---

## 4. Feature Redundancy & Interventional SHAP Limitations (`feature_correlations_primary_c.csv`)

Strong cross-sectional Spearman correlations (`|rho| >= 0.25`) exist among the BRFSS predictors on the `n = 1,000` test explanation sample:
- `GenHlth` (`H`) ↔ `PhysHlth` (`H`): **`+0.4544`**
- `Education` (`D`) ↔ `Income` (`D`): **`+0.4520`**
- `GenHlth` (`H`) ↔ `DiffWalk` (`H`): **`+0.4250`**
- `PhysHlth` (`H`) ↔ `DiffWalk` (`H`): **`+0.4167`**
- `GenHlth` (`H`) ↔ `Income` (`D`): **`-0.3564`**
- `HighBP` (`H`) ↔ `Age` (`D`): **`+0.3453`**
- `MentHlth` (`H`) ↔ `PhysHlth` (`H`): **`+0.3120`**
- `DiffWalk` (`H`) ↔ `Income` (`D`): **`-0.3053`**
- `HighBP` (`H`) ↔ `GenHlth` (`H`): **`+0.3047`**
- `HighBP` (`H`) ↔ `HighChol` (`H`): **`+0.2996`**
- `PhysActivity` (`L`) ↔ `GenHlth` (`H`): **`-0.2577`** and ↔ `DiffWalk` (`H`): **`-0.2540`**

**Methodological Limitation:** Both `TreeExplainer(feature_perturbation="interventional")` and `LinearExplainer(Independent)` evaluate off-manifold marginal feature perturbations assuming independent features when breaking correlations. Consequently, correlated predictors (`GenHlth` vs `PhysHlth`/`DiffWalk`/`PhysActivity`; `Education` vs `Income`) split predictive attribution according to model split frequency rather than causal effect, reinforcing why Step 6 SHAP rankings must be interpreted strictly as **model attribution under correlation**, not causal feature importance.

---

## 5. Local Explanations (`Primary C`, Anonymous Test Observations)

Four representative median-probability test observations were selected from `XGBoost Primary C` predictions under the frozen validation threshold `tau_F1` (`local_selected_observations.csv`, `local_explanations_primary_c.csv`):

| Outcome | `row_id` | `y_true` | XGB `y_prob` (pred `tau_F1`/`screen`) | RF `y_prob` | LR `y_prob` | XGB Key Positive Drivers (`shap > 0`) | XGB Key Negative Drivers (`shap < 0`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **True Positive (TP)** | `158678` | `1` | `0.4020` (`1` / `1`) | `0.3738` | `0.3855` | `GenHlth=4` (`+0.646`), `Age=12` (`+0.505`), `Income=1` (`+0.349`), `HighBP=1` (`+0.348`), `HeartDisease=1` (`+0.328`), `BMI=31` (`+0.321`) | `HighChol=0` (`-0.188`), `Sex=0` (`-0.085`), `MentHlth=3` (`-0.054`), `DiffWalk=0` (`-0.035`) |
| **True Negative (TN)** | `30895` | `0` | `0.0395` (`0` / `0`) | `0.0417` | `0.0513` | `HighChol=1` (`+0.318`), `BMI=30` (`+0.244`), `Sex=1` (`+0.137`), `MentHlth=0` (`+0.081`) | `GenHlth=2` (`-0.344`), `Age=6` (`-0.338`), `HighBP=0` (`-0.252`), `Income=8` (`-0.215`), `HeartDisease=0` (`-0.043`) |
| **False Positive (FP)** | `34325` | `0` | `0.3314` (`1` / `1`) | `0.3708` | `0.4023` | `GenHlth=5` (`+0.916`), `HighBP=1` (`+0.494`), `Education=2` (`+0.458`), `HighChol=1` (`+0.417`), `Age=10` (`+0.306`), `Income=1` (`+0.252`) | `BMI=19` (`-0.767`), `PhysHlth=30` (`-0.137`), `NoDocbcCost=1` (`-0.078`), `Sex=0` (`-0.066`) |
| **False Negative (FN)** | `80687` | `1` | `0.1296` (`0` / `0`) | `0.1652` | `0.1374` | `BMI=36` (`+0.803`), `HighChol=1` (`+0.300`), `Age=9` (`+0.193`), `DiffWalk=1` (`+0.177`), `Income=5` (`+0.104`) | `GenHlth=2` (`-0.390`), `HighBP=0` (`-0.332`), `Sex=0` (`-0.117`), `HeartDisease=0` (`-0.044`) |

### Local Case Insights
- **Consistency Across Model Families:** For all four observations (`158678`, `30895`, `34325`, `80687`), XGBoost, Random Forest, and Logistic Regression assign very similar predicted probabilities (`0.37–0.40` on TP and FP; `0.04–0.05` on TN; `0.13–0.17` on FN) and agree on the top directional feature drivers.
- **Why FP (`row_id=34325`) Triggered Positive:** Even with lean `BMI=19` (`-0.767` in XGB, `-0.480` in LR, `-0.065` in RF prob), severe self-rated poor general health (`GenHlth=5`, `+0.916`), hypertension (`HighBP=1`), high cholesterol (`HighChol=1`), older age (`Age=10`), and low SES (`Education=2`, `Income=1`) pushed the risk score well above the F1 threshold.
- **Why FN (`row_id=80687`) Was Missed:** Despite elevated `BMI=36` (`+0.803` XGB, `+0.493` LR, `+0.073` RF prob), `HighChol=1`, and `DiffWalk=1`, reporting good self-rated health (`GenHlth=2`, `-0.390`) and normal blood pressure (`HighBP=0`, `-0.332`) offset the elevated BMI enough to fall below both `tau_F1` and `tau_screen` (`y_prob = 0.1296`).

---

## 6. Visual Diagnostics Generated

Eight high-resolution figures were saved under `artifacts/phase3/explainability/figures/`:
1. `exp_fig1_xgb_c_beeswarm.png` — SHAP beeswarm across all `21` features on `XGBoost Primary C` (`n = 1,000`).
2. `exp_fig2_global_importance_bars.png` — Side-by-side normalized share (`%`) of top `15` features across `XGBoost`, `Random Forest`, and `Logistic Regression` on `Primary C`.
3. `exp_fig3_feature_group_shares.png` — Feature-group (`L`, `H`, `D`) attribution shift across `A -> B -> C` (`XGB`, `RF`, `LR`) and `C -> C-S1 -> C-S2` (`XGB`).
4. `exp_fig4_xgb_c_dependence.png` — SHAP dependence scatter plots for `GenHlth`, `BMI`, `Age`, and `HighBP` (`XGBoost Primary C`).
5. `local_fig1_tp.png`, `local_fig2_tn.png`, `local_fig3_fp.png`, `local_fig4_fn.png` — SHAP waterfall explanations on `XGBoost Primary C` for anonymous test observations `158678`, `30895`, `34325`, and `80687`.
