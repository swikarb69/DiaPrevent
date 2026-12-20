# DiaPrevent Reproducibility, Methodology & System-Boundary Guide

**Document:** `docs/research/reproducibility_and_methodology_guide.md`  
**Authoritative Code & Protocols:** `src/data/`, `src/models/`, `src/evaluation/`, `reports/phase2_research_protocol.md`, `reports/phase3_modeling_protocol.md`

---

## 1. Environment & Exact Dependency Versions

All Phase 1–3 research results reported in [diaprevent_research_paper.md](diaprevent_research_paper.md) were produced deterministically with `random_state = 42` inside a dedicated Python `3.11.15` virtual environment:

| Package / Runtime | Exact Verified Version | Role |
|---|---|---|
| Python | `3.11.15` | Interpreter (`py -3.11 -m venv .venv`) |
| `scikit-learn` | `1.9.1` | Preprocessing pipelines, `LogisticRegression`, `RandomForestClassifier`, metrics |
| `xgboost` | `3.2.0` | Histogram gradient-boosted trees (`XGBClassifier`, `tree_method="hist"`) |
| `shap` | `0.51.0` | Interventional `TreeExplainer` & `LinearExplainer` |
| `numpy` / `pandas` / `scipy` | `2.4.6` / `3.1.2` / `1.17.1` | Array ops, tabular data, bootstrap, exact log-space McNemar & logistic calibration |
| `matplotlib` / `joblib` / `pytest` | `3.11.2` / `1.6.0` / `9.2.0` | Publication plots, serialized pipelines, regression verification |

---

## 2. Clean-Clone End-to-End Reproduction Steps

Raw UCI data (`data/`) and trained model artifacts (`artifacts/phase3/`) are excluded from Git tracking via `.gitignore`. A clean repository clone can reproduce every experimental split, model, test metric, statistical contrast, calibration audit, and SHAP explanation from the repository root (`D:\00. GITHUB\DiaPrevent`):

```powershell
# 0. Create and activate isolated Python 3.11 environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 1. Acquire official UCI ID 891 dataset & execute EDA notebook
python src/data/acquire_dataset.py
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=python3 notebooks/01_dataset_exploration.ipynb

# 2. Generate Dual-Control deterministic splits & manifests (seed = 42)
python -m src.data.prepare_datasets

# 3. Train & evaluate all 57 models (19 tracks x 3 model families)
python -m src.models.logistic_regression
python -m src.models.random_forest
python -m src.models.xgboost

# 4. Run statistical inference, native probability calibration audit & SHAP decomposition
python -m src.evaluation.model_comparison
python -m src.evaluation.calibration
python -m src.evaluation.explainability

# 5. Execute research regression tests
python -m pytest tests -v
```

---

## 3. Immutable Input & Output Checksums (`SHA-256`)

All downstream tables, figures, and application bundles tie cryptographically to the following verified SHA-256 digests:

| Artifact Path | SHA-256 Digest |
|---|---|
| `data/raw/diabetes_health_indicators.csv` | `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF` |
| `data/processed/manifests/primary_split_manifest.csv` | `294D56BAB61CD98C35A1008FE67F67303A3084B839779E15DF8FB10AB97EF6B0` |
| `data/processed/manifests/dedup_split_manifest.csv` | `94D7800FF14888B69C16FA7562B58B0373B8262C5ADA8B8A93644B4CAE4DB6F4` |
| `data/processed/manifests/sensitivity_splits.csv` | `380F1F1A91CF24E11F84180D7ED663EB2FF18E40C4F18856D67110F189D85F3C` |
| `artifacts/phase3/logistic_regression/summary/run_manifest.json` | `563D9189A0B6CB8159010FD97799C5F706578B6D717B8209082BDED40D6C0F4B` |
| `artifacts/phase3/random_forest/summary/run_manifest.json` | `396BAC5ABCB0F6B453AA205761F12C2A51FBD026E9FEC365CE9E7F6C0134AC50` |
| `artifacts/phase3/xgboost/summary/run_manifest.json` | `5E91B471BAE7BBA95F0695B8990E201E4AB281C103DD29DD0AC5F1FDA3C19295` |
| `artifacts/phase3/xgboost/primary/C/model.joblib` (runtime bundle) | `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF` |
| `artifacts/phase3/model_comparison/comparison_manifest.json` | `22191E04DD36D40B173789BC77B09A7D65297AF3A31823463CF5459EE2DCF658` |
| `artifacts/phase3/calibration/calibration_manifest.json` | `647DBB35079DA73326D04965972FD92930FAB9755326F4A8FA38C5F0CE89AB13` |
| `artifacts/phase3/explainability/explainability_manifest.json` | `0E21C4156F787EA7BC2947CBC381FB4C41FAC755D098BEA1A1EED7FAF8839BEF` |

---

## 4. Research-to-Application Boundary Summary

When moving from experimental modeling (Phases 1–3) to the web platform (Phases 4–5; detailed in [ml_integration_design.md](../architecture/ml_integration_design.md) and [security_privacy_and_medical_safety.md](../architecture/security_privacy_and_medical_safety.md)):

1. **Selected Inference Pipeline:** Only the unweighted `XGBoost Primary C` model (`xgb_d5_lr0.05_unweighted`) is staged via `scripts/bootstrap_model_bundle.py`, verified fail-closed by SHA-256 checksum on startup (`503 MODEL_ARTIFACT_UNAVAILABLE` if absent or modified). Cost-weighted models (such as `Primary C-S2 XGBoost`, `Brier = 0.1827`) are explicitly excluded from runtime probability scoring.
2. **Population & Consent Gating:** Runtime ML endpoints accept requests strictly from consented adults (`is_adult = true`, `diabetes_care_status == 'none'`, plus active `privacy_policy` and `research_ml_disclaimer` consents). Minors (`< 18`), `'unsure'` respondents, and users reporting known prediabetes or diabetes receive `HTTP 403` and are directed to educational or clinical-clarification pathways.
3. **Categorical Framing & AI Coach Isolation:** Application UIs display qualified categorical alignment tiers anchored to frozen validation operating points ($\tau^*_{\text{screen}} = 0.16$, $\tau^*_{\text{F1}} = 0.23$) alongside directional SHAP factors and non-reassurance disclaimers—never raw predicted probability percentages or diagnostic labels. The AI Coach strips personal identifiers before calling configurable cloud LLM APIs and enforces pre/post deterministic clinical safety filters.
