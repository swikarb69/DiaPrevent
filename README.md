# DiaPrevent

**AI-Assisted Diabetes Risk Assessment and Preventive Health Platform**

DiaPrevent is a university research project investigating data-driven diabetes-status screening and preventive health analytics using structured public health survey data.

## Research Scope & Dataset Limitations

- **Primary Dataset:** [CDC Diabetes Health Indicators — UCI Machine Learning Repository (ID: 891)](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators) (DOI: `10.24432/C53919`), derived from CDC Behavioral Risk Factor Surveillance System (BRFSS) 2014 survey responses.
- **Target Limitation:** `Diabetes_binary = 0` indicates no diabetes (`218,334` rows, `86.07%`), while `Diabetes_binary = 1` combines **prediabetes and diabetes** (`35,346` rows, `13.93%`). It is not a confirmed-diabetes-only label and does not distinguish diabetes subtypes.
- **Cross-Sectional Scope:** All survey indicators and target labels were collected simultaneously. **This dataset does not predict future diabetes onset**; it supports cross-sectional diabetes-status classification only.
- **Population & Measurement Scope:** Responses represent self-reported U.S. adult (`18+`) telephone survey data rather than clinical laboratory biomarkers (e.g., HbA1c or fasting plasma glucose) and do not validate pediatric risk assessment.
- **Phase 1 Boundary:** Phase 1 covers dataset acquisition, verification, exploratory data analysis, and documentation. No machine learning models are trained in Phase 1.

## Project Structure

```text
DiaPrevent/
├── data/
│   ├── raw/                             # Local raw CSV storage (ignored by Git)
│   └── processed/                       # Future processed datasets (ignored by Git)
├── docs/
│   └── architecture/                    # Phase 4 product, system, DB, API, security & ML design docs
├── notebooks/
│   └── 01_dataset_exploration.ipynb     # Phase 1 exploratory data analysis notebook
├── src/
│   └── data/
│       └── acquire_dataset.py           # Reproducible UCI dataset download script
├── reports/
│   ├── dataset_profile.md               # Verified dataset profile and research limitations
│   ├── phase2_research_protocol.md      # Phase 2 Dual-Control splitting & preprocessing protocol
│   ├── phase2_preprocessing_report.md   # Phase 2 preprocessing & split verification report
│   ├── phase3_modeling_protocol.md      # Phase 3 pre-registered modeling & statistical protocol
│   ├── phase3_logistic_regression_report.md
│   ├── phase3_random_forest_report.md
│   ├── phase3_xgboost_report.md
│   ├── phase3_model_comparison_report.md
│   ├── phase3_calibration_report.md
│   ├── phase3_explainability_report.md
│   └── phase3_final_experimental_report.md  # Consolidated Phase 1–3 research report
├── requirements.txt
├── .gitignore
└── README.md
```

## Environment Setup (Python 3.11)

1. Clone the repository and enter the project root:

```powershell
git clone https://github.com/swikarb69/DiaPrevent.git
cd DiaPrevent
```

2. Create and activate a Python 3.11 virtual environment (Windows PowerShell):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

*(If Python 3.11 is installed via a Conda environment or custom path, pass that `python.exe` path when creating `.venv`, e.g., `& "C:\path\to\python311\python.exe" -m venv .venv`.)*

3. Upgrade `pip` and install Phase 1 dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Dataset Acquisition

Raw data is **not committed to GitHub** (to respect UCI/upstream licensing terms and repository hygiene) and must be downloaded locally before running the notebook.

Run from the repository root with `.venv` activated:

```powershell
python src/data/acquire_dataset.py
```

This fetches UCI Dataset ID `891` via `ucimlrepo` and writes `data/raw/diabetes_health_indicators.csv` (`253,680` rows x `22` columns: `21` features + `Diabetes_binary`). Re-running without `--force` skips overwriting an existing file; pass `--force` to re-download:

```powershell
python src/data/acquire_dataset.py --force
```

## Exploratory Data Analysis & Documentation

- **EDA Notebook:** `notebooks/01_dataset_exploration.ipynb`
- **Dataset Profile Report:** `reports/dataset_profile.md`

### Running the Notebook (from Repository Root)

Ensure `.venv` is activated and `data/raw/diabetes_health_indicators.csv` has been acquired, then launch JupyterLab or execute the notebook end-to-end:

```powershell
# Interactive JupyterLab session
jupyter lab notebooks/01_dataset_exploration.ipynb

# Or headless end-to-end execution
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=python3 notebooks/01_dataset_exploration.ipynb
```

## Phase 1 Completion Summary

- **Reproducible Acquisition:** Implemented `src/data/acquire_dataset.py` to fetch, validate, and store UCI Dataset ID `891` locally without modifying raw values or committing raw data.
- **Data Verification & EDA:** Verified `253,680` rows x `22` columns, `0` missing values, `24,206` duplicate feature+target profiles (`9.54%`), and a `6.18:1` class imbalance (`86.07%` vs `13.93%`) in `notebooks/01_dataset_exploration.ipynb`.
- **Research Profile:** Documented all 21 feature definitions, variable scale caveats (binary vs. ordinal vs. numerical), cross-sectional associations, leakage risks, and limitations in `reports/dataset_profile.md`, establishing the Phase 2 research question comparing lifestyle-only, health-indicator-only, and combined feature sets.

## Phase 2: Preprocessing & Dual-Control Splitting

- **Protocol & Report:** See `reports/phase2_research_protocol.md` and `reports/phase2_preprocessing_report.md`.
- **Generate Processed Splits & Manifests** (saved under `data/processed/`, ignored by Git):

```powershell
python -m src.data.prepare_datasets
```

- **Run Automated Pipeline Tests:**

```powershell
pytest -v
```

## Phase 3: Modeling, Statistical Testing, Calibration & Explainability (Complete)

- **Consolidated Final Research Report:** [`reports/phase3_final_experimental_report.md`](reports/phase3_final_experimental_report.md)
- **Research Objective:** Evaluates whether combining `5` lifestyle indicators (`L`) with `12` health indicators (`H`) improves cross-sectional `Diabetes_binary` classification (`0` = no diabetes; `1` = prediabetes or diabetes) beyond demographic adjustment (`D`, `4` features) or using either group independently.
- **Completed Stages (Steps 1–7):**
  - **Modeling Protocol & Baselines:** [`reports/phase3_modeling_protocol.md`](reports/phase3_modeling_protocol.md), [`reports/phase3_logistic_regression_report.md`](reports/phase3_logistic_regression_report.md), [`reports/phase3_random_forest_report.md`](reports/phase3_random_forest_report.md), [`reports/phase3_xgboost_report.md`](reports/phase3_xgboost_report.md) (`57` total runs across `10` primary, `6` own-signature sensitivity, and `3` deduplicated tracks × `3` model families; `XGBoost C` achieved test `PR-AUC = 0.4383` vs. `0.1397` base rate).
  - **Statistical Comparison:** [`reports/phase3_model_comparison_report.md`](reports/phase3_model_comparison_report.md) (`B = 1,000` stratified paired bootstrap, Holm–Bonferroni $m = 24$, and paired McNemar tests on `n = 37,867` identical primary test rows).
  - **Calibration & SHAP Explainability:** [`reports/phase3_calibration_report.md`](reports/phase3_calibration_report.md) and [`reports/phase3_explainability_report.md`](reports/phase3_explainability_report.md) (unweighted `XGBoost C` native `Brier = 0.0966`, prior-odds shift audit on cost-weighted winners, and interventional SHAP confirming `GenHlth`, `Age`, `BMI`, `HighBP`, and `HighChol` dominance).
- **Methodological Limitations:** Findings reflect cross-sectional, self-reported U.S. adult (`18+`) BRFSS 2014 survey associations (`Diabetes_binary = 1` combines prediabetes and diabetes) and do **not** establish causality, future diabetes onset, pediatric applicability, or clinical diagnostic validity.
- **Reproduce Phase 3 Pipeline** (saves artifacts under `artifacts/phase3/`, ignored by Git):

```powershell
python -m src.models.logistic_regression
python -m src.models.random_forest
python -m src.models.xgboost
python -m src.evaluation.model_comparison
python -m src.evaluation.calibration
python -m src.evaluation.explainability
python -m pytest -v
```

## Phase 4: Product Architecture & Technical Design (Pre-Implementation)

Architecture specifications bridging Phases 1–3 research into the proposed DiaPrevent web platform live under [`docs/architecture/`](docs/architecture/product_requirements.md):

- [`product_requirements.md`](docs/architecture/product_requirements.md) — Eligibility pathways (`18+` affirmed non-diabetic/non-prediabetic assessment vs. `< 18` / `'unsure'` / prediabetes / diagnosed pathways), MVP/Secondary/Future scope.
- [`system_architecture.md`](docs/architecture/system_architecture.md) — Modular FastAPI + React/TS/Vite + PostgreSQL/SQLite stack & sequence diagrams.
- [`database_design.md`](docs/architecture/database_design.md) — Normalized `15`-table relational schema (`10` MVP + `5` Secondary) & ER diagram.
- [`api_design.md`](docs/architecture/api_design.md) — REST `/api/v1` endpoint contracts & error schema.
- [`security_privacy_and_medical_safety.md`](docs/architecture/security_privacy_and_medical_safety.md) — Argon2id, token rotation, threat model, upload & LLM guardrails.
- [`ml_integration_design.md`](docs/architecture/ml_integration_design.md) — `XGBoost Primary C` integration, `21`-feature contract, operating points & single-row SHAP rules.
- [`implementation_roadmap.md`](docs/architecture/implementation_roadmap.md) — Phased MVP milestones, testing strategy & resolved `U1`–`U5` decisions.

## Phase 5: Core MVP Application (`backend/` & `frontend/`)

- **Backend ([`backend/`](backend/README.md)):** Modular FastAPI + SQLAlchemy 2.0 + Alembic foundation (`10` MVP tables) implementing Argon2id/JWT auth, `HttpOnly` refresh rotation, append-only consent ledger, server-side cohort eligibility gate (`18+` & `diabetes_care_status == 'none'` + consents vs. `<18` / `'unsure'` / `'prediabetes'` / `'diagnosed_*'` pathways), SHA-256-verified `XGBoost Primary C` assessment & interventional SHAP (`scripts/bootstrap_model_bundle.py`), JSON privacy export, password-verified account deletion, and safe retrieval-augmented AI Health Coach.
- **Frontend ([`frontend/`](frontend/README.md)):** React 18 + TypeScript + Vite + Tailwind CSS SPA holding access tokens strictly in memory, enforcing unchecked explicit consents, rendering qualified operating-point bands (`tau_screen = 0.16`, `tau_f1 = 0.23`, never raw probabilities) with log-odds SHAP factor charts, grounded CDC/NIDDK/ADA/WHO citations, emergency triage notices, and privacy export/deletion.

### Prerequisites & Dependency Setup

- **Python `3.11+`** (tested with Python `3.11.15` in `.venv`) and **Node.js / npm** (tested with Node `v24.16.0` and npm `11.13.0`).
- Install backend & research dependencies into `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r backend/requirements.txt
npm --prefix frontend install
```

### Environment Configuration, Database & Model Bundle

1. Copy environment templates (never commit real `.env` files):
   - Copy [`backend/.env.example`](backend/.env.example) to `backend/.env`. Set `DATABASE_URL` (e.g., `sqlite:///./diaprevent_dev.db` for local development or PostgreSQL `postgresql+psycopg://...` for server deployments) and `MODEL_BUNDLE_DIR=../artifacts/bundle`. In `staging`/`production`, set an explicit `>= 32`-char `JWT_SECRET_KEY`.
   - Optionally copy [`frontend/.env.example`](frontend/.env.example) to `frontend/.env` (leave `VITE_API_BASE_URL` blank when using Vite's local proxy).
2. Bootstrap and verify the self-contained Phase 3 ML runtime bundle (after running Phases 2–3 locally):

```powershell
.\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py
.\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py --verify-only
```

3. Apply Alembic migrations (`001_mvp_core`):

```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m alembic current
```

### Launching Backend, Optional AI Coach Provider & Frontend

```powershell
# Terminal 1 — FastAPI API (run inside backend/)
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Vite Frontend (proxies /api and /health to 127.0.0.1:8000)
cd frontend
npm run dev
```

- **Optional AI Coach LLM Provider (`U1`):** Leave `LLM_PROVIDER=none` to fail closed (`503 LLM_UNAVAILABLE`) on non-emergency prompts while still triggering deterministic pre-LLM emergency guidance. To enable grounded natural-language replies, set `LLM_PROVIDER=openai` or `gemini` with `LLM_API_KEY` and `LLM_MODEL` (or optional local `LLM_PROVIDER=ollama`).

### Verification Commands

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q backend/app backend/tests scripts src tests
.\.venv\Scripts\python.exe -m ruff check backend/app backend/tests scripts
.\.venv\Scripts\python.exe -m ruff format --check backend/app backend/tests scripts
.\.venv\Scripts\python.exe -m mypy backend/app
.\.venv\Scripts\python.exe -m pytest -v
npm --prefix frontend test
npm --prefix frontend run build
git diff --check
```

### Known MVP Limitations & Troubleshooting

- **Operational Infrastructure Deferred:** Password resets use `DevEmailSink` in `development`/`test` (SMTP transport is deferred in staging/production). Rate limiting uses single-process `InMemoryRateLimiter` (Redis is required before horizontal multi-worker deployment). Live PostgreSQL migration testing (`pytest -m postgresql`) requires setting `DIAPREVENT_TEST_POSTGRES_URL` to a disposable PostgreSQL instance; SQLite and offline PostgreSQL DDL compilation are verified by default.
- **Secondary Extensions Deferred:** Tables `medical_reports`, `extracted_report_values`, `health_measurements`, `activity_logs`, `lifestyle_logs` and OCR/wearables remain out of Core First MVP scope.
- **Troubleshooting:** If `/health/ready` returns `503` with `ml_inference: "unavailable"`, re-run `scripts/bootstrap_model_bundle.py --verify-only` and check `MODEL_BUNDLE_DIR`. If Windows Git hits SChannel root errors on `push`/`ls-remote`, pass `-c http.sslBackend=openssl -c http.version=HTTP/1.1` per command without disabling SSL verification.

## Attribution & Licensing

- **Repository Attribution:** CDC Diabetes Health Indicators, UCI Machine Learning Repository (Dataset ID `891`, DOI `10.24432/C53919`), derived from CDC BRFSS 2014 survey data (`https://www.cdc.gov/brfss/annual_data/annual_2014.html`).
- **License & Redistribution:** The official UCI dataset page states *"See linked dataset for licensing info"* without an explicit standalone redistribution grant. Accordingly, `data/raw/` is excluded via `.gitignore` and data is retrieved directly from UCI.
