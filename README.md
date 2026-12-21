# DiaPrevent

**AI-Assisted Diabetes-Status Assessment & Preventive Health Education Platform**

DiaPrevent is a university capstone research and software engineering project combining a leakage-controlled machine learning study on U.S. adult public health survey data with a safeguarded full-stack web platform for diabetes-status risk awareness and preventive health education.

> **Important Medical & Research Disclaimer:**
> DiaPrevent is an **experimental research and educational application**, **NOT** a medical diagnostic device, clinically validated screening tool, or future diabetes-onset predictor. Because the underlying CDC BRFSS survey data is cross-sectional, self-reported, adult-only (`18+`), and merges prediabetes with diabetes (`Diabetes_binary = 1`), all model outputs represent statistical cross-sectional alignment rather than clinical diagnosis, causal etiology, or individual risk guarantees. Do **not** use DiaPrevent outputs to diagnose conditions, start or adjust medications, or delay confirmatory laboratory testing (`HbA1c` / fasting plasma glucose).

---

## Contents

1. [Purpose, Research Question & Key Results](#1-purpose-research-question--key-results)
2. [System Architecture, Features & Technology Stack](#2-system-architecture-features--technology-stack)
3. [Repository Map & Academic Deliverables](#3-repository-map--academic-deliverables)
4. [Local Installation, Startup & Docker Compose](#4-local-installation-startup--docker-compose)
5. [Verification & Testing Commands](#5-verification--testing-commands)
6. [Known Operational & Research Limitations](#6-known-operational--research-limitations)

---

## 1. Purpose, Research Question & Key Results

### Why DiaPrevent Was Developed
Approximately `12.0%` of the U.S. population lives with diabetes (`27.6%` undiagnosed) and over `40%` of U.S. adults meet criteria for prediabetes, with roughly `8 in 10` unaware of their glycemic status. Public health surveys provide accessible behavioral and self-reported health indicators without immediate laboratory sampling, yet naive machine learning pipelines suffer from class imbalance distortion, covariate profile leakage, confounding between clinical access and lifestyle habits, and uncalibrated probability outputs. DiaPrevent addresses both the scientific question and safe software translation.

### Primary Research Question
> *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"*

### Dataset & Limitations (`UCI ID: 891`)
- **Official Source:** [CDC Diabetes Health Indicators — UCI Machine Learning Repository (ID: 891)](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators) (DOI: `10.24432/C53919`), derived from CDC Behavioral Risk Factor Surveillance System (BRFSS) 2014 adult telephone survey responses.
- **Dimensions & Target:** `253,680` adult records × `22` `int64` columns (`21` predictors + `Diabetes_binary`), `0` missing values, and a **`6.18 : 1`** imbalance (`86.07%` negative vs. `13.93%` positive where `1` combines **prediabetes and diabetes**).
- **Multiplicity & Floor:** Contains `24,206` exact 22-column duplicates (`9.54%`) and `1,566` conflicting-label 21-feature profiles (`0.65%` irreducible Bayes conflict floor) without persistent respondent IDs.

### Experimental Approach & Main Findings
- **Dual-Control Group Splitting:** Evaluates `10` domain feature tracks across Lifestyle (`L`, 5), Health Indicators (`H`, 12), Demographics (`D`, 4), Healthcare-access exclusions (`S1`), and Downstream-symptom exclusions (`S2`) over a shared `21`-feature-grouped `70/15/15` split (`177,902 / 37,911 / 37,867`, `0` cross-split 21-feature overlap), `6` own-signature reduced sensitivity splits, and a `229,474`-row exact `(X, y)` deduplicated split (`57` total runs across Logistic Regression, Random Forest, and XGBoost).
- **Headline Primary Test Results (`n = 37,867`, chance PR-AUC = `0.1397`):**
  - **Best Model (`XGBoost Primary C`, unweighted):** `PR-AUC = 0.4383 [0.4263, 0.4503]`, `ROC-AUC = 0.8311 [0.8257, 0.8364]`, `Brier = 0.0966`, logistic calibration slope `0.9973`, quantile `ECE = 0.0041`, and validation-frozen screening balance (`tau_screen = 0.16`: recall `0.7501`, specificity `0.7463`; `tau_F1 = 0.23`: `F1 = 0.4702`).
  - **Holm–Bonferroni Paired Inference ($m = 24$, `B = 1,000`):** Health indicators provide the dominant discriminative signal (`C vs. A`: `+0.1536` to `+0.1694` PR-AUC, `p_holm = 0.0240`). Adding `5` binary lifestyle variables on top of `H+D` (`C vs. B`) yields a statistically significant yet practically small improvement in XGBoost (`+0.0038`, `p_holm = 0.0360`) and Logistic Regression (`+0.0028`, `p_holm = 0.0240`), whereas Random Forest's `+0.0027` increment does not survive Holm adjustment (`p_holm = 0.1000`). Both tree ensembles outperform Logistic Regression on `B` and `C` (`+0.0200` to `+0.0224` PR-AUC, `p_holm = 0.0240`), while `XGBoost vs. Random Forest` PR-AUC differences are not significant (`p_holm >= 0.2160`).
  - **Explainability & Calibration:** Interventional SHAP rankings agree across all three families (`GenHlth`, `Age`, `BMI`, `HighBP`, `HighChol`), explaining how `L` attribution shrinks from `26.55%` (`XGB A`) to `5.04%` (`XGB C`) under correlated health indicators (associative, not causal). Cost-weighted winners (`scale_pos_weight = 6.1845`, e.g., `XGBoost C-S2` `Brier = 0.1827`) shift predicted probabilities via prior-odds bias (`+ln(w)`), motivating strict exclusion of weighted scores from probability displays.

![DiaPrevent Research Workflow](docs/research/figures/fig1_dual_control_workflow.png)
*Figure: DiaPrevent Phase 1–3 Dual-Control methodology, statistical evaluation, calibration/SHAP audit, and safeguarded application boundary.*

---

## 2. System Architecture, Features & Technology Stack

### Core Architecture & Stack
- **Backend (`backend/`):** Python `3.11`, FastAPI, Pydantic v2, SQLAlchemy 2.0 ORM (`10` Core MVP tables), Alembic (`001_mvp_core`), PostgreSQL `16` / local SQLite, `argon2-cffi`, `PyJWT`, `scikit-learn 1.9.1`, `xgboost 3.2.0`, `shap 0.51.0`, `httpx`.
- **Frontend (`frontend/`):** React `18`, TypeScript `~5.6`, Vite `6`, Tailwind CSS `3`, React Router `6`, Lucide icons, Vitest, Playwright.
- **Container & Reverse Proxy:** Multi-service [`docker-compose.yml`](docker-compose.yml) orchestrating `postgres:16-alpine`, one-shot `migrate`, non-root `backend`, and unprivileged `nginx:1.27-alpine` serving the SPA and proxying `/api/` and `/health/`.

### Implemented Application Features
- **Authentication & Privacy Lifecycle:** Email/password registration (`12..128` chars, Argon2id), short-lived in-memory Bearer access JWTs (`15` min), `HttpOnly; SameSite=Lax` rotating refresh cookies (`7` days) with token-family reuse detection, append-only consent ledger (`privacy_policy`, `research_ml_disclaimer`, `ai_coach_disclaimer`), JSON data export, and password-verified account deletion.
- **Server-Side Eligibility Pathways:** Only consented adults (`18+`) affirming no known diabetes or prediabetes (`diabetes_care_status == 'none'`) may invoke the ML endpoint; `<18`, `'unsure'`, `'prediabetes'`, and diagnosed cohorts receive `403` and route to educational/clarification pathways.
- **21-Feature Assessment & Qualified Interpretation:** Validated BRFSS intake wizard, height/weight integer BMI calculator, SHA-256-verified `XGBoost Primary C` inference (`fail-closed` `503` if absent or altered), qualified operating-point tiers (`0.16` screening / `0.23` F1 — never raw probabilities), non-reassurance notices, and local interventional SHAP driver explanations.
- **Safe AI Health Coach:** Grounded static CDC/NIDDK/ADA/WHO retrieval (`rag_service.py`), deterministic pre-LLM emergency red-flag triage, PII stripping (`coach_safety.py`), configurable cloud/local provider abstraction (`openai`, `gemini`, optional `ollama`, or fail-closed `none`), and post-LLM diagnosis/dosing filtering.

### Security Architecture Summary
- Strict separation of in-memory access tokens and `HttpOnly` refresh cookies (`Origin`/`Referer` CSRF protection on cookie endpoints).
- Secrets redacted from structured JSON logs (`password`, `token`, `secret`, `email`, `inputs_json`, `coach_messages`, DB credentials); Swagger/ReDoc/OpenAPI disabled when `APP_ENV=production`.
- Unprivileged runtime containers (`diaprevent` UID `10001`, `nginx-unprivileged` on `:8080`) and read-only bundle mounts (`/app/bundle:ro`).

---

## 3. Repository Map & Academic Deliverables

| Directory / File | Contents |
|---|---|
| [`docs/research/diaprevent_research_paper.md`](docs/research/diaprevent_research_paper.md) | Complete academic research paper (+ [PDF](docs/research/diaprevent_research_paper.pdf), [DOCX](docs/research/diaprevent_research_paper.docx), and [Research Hub](docs/research/README.md)) |
| [`docs/handover/`](docs/handover/final_handover_checklist.md) | Faculty handover suite: [Demo Guide](docs/handover/demo_guide.md), [Presentation](docs/handover/DiaPrevent_Project_Presentation.pptx), [Viva Q&A](docs/handover/viva_questions_and_answers.md), [Handover Checklist](docs/handover/final_handover_checklist.md) |
| [`docs/architecture/`](docs/architecture/system_architecture.md) | Phase 4 product requirements, system architecture, schema, API, security & ML design |
| [`reports/`](reports/phase3_final_experimental_report.md) | Phase 1–3 experimental reports, Phase 5.12 ledgers, and Phase 5.13 audit & handover reports |
| [`src/`](src/) & [`tests/`](tests/) | Reproducible UCI acquisition, Dual-Control splits, LR/RF/XGB runners, stats/calibration/SHAP & tests |
| [`backend/`](backend/README.md) & [`frontend/`](frontend/README.md) | Modular FastAPI server, Alembic migrations, React TypeScript SPA, Vitest & Playwright specs |
| [`scripts/`](scripts/) | `bootstrap_model_bundle.py` (runtime ML bundle SHA-256 packager) & `run_e2e_backend.py` |

---

## 4. Local Installation, Startup & Docker Compose

### A. Prerequisites & Environment Setup (Python `3.11+`, Node.js `20+`)
```powershell
git clone https://github.com/swikarb69/DiaPrevent.git
cd DiaPrevent

# Python 3.11 virtual environment + research & backend packages
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r backend/requirements.txt

# Frontend dependencies
npm --prefix frontend install
```

### B. Research Reproduction & Runtime Bundle Bootstrap
Raw UCI data (`data/`) and trained model binaries (`artifacts/`) are gitignored. To reproduce the research pipeline from scratch and package `artifacts/bundle/`:
```powershell
# 1. Acquire official UCI ID 891 CSV and generate Dual-Control splits
.\.venv\Scripts\python.exe src/data/acquire_dataset.py
.\.venv\Scripts\python.exe -m src.data.prepare_datasets

# 2. Train & evaluate LR, RF, and XGBoost (57 runs), stats, calibration & SHAP
.\.venv\Scripts\python.exe -m src.models.logistic_regression
.\.venv\Scripts\python.exe -m src.models.random_forest
.\.venv\Scripts\python.exe -m src.models.xgboost
.\.venv\Scripts\python.exe -m src.evaluation.model_comparison
.\.venv\Scripts\python.exe -m src.evaluation.calibration
.\.venv\Scripts\python.exe -m src.evaluation.explainability

# 3. Package and verify self-contained runtime bundle (`artifacts/bundle/`)
.\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py
.\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py --verify-only
```
Key reproducibility digests: Raw CSV `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`; runtime `model.joblib` `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF` (see [`reproducibility_and_methodology_guide.md`](docs/research/reproducibility_and_methodology_guide.md)).

### C. Local Environment, Migrations & App Startup
1. Copy [`backend/.env.example`](backend/.env.example) to `backend/.env` (never commit `.env`), configure `DATABASE_URL` (e.g., `sqlite:///./diaprevent_dev.db` or PostgreSQL) and `MODEL_BUNDLE_DIR=../artifacts/bundle`, and optionally copy [`frontend/.env.example`](frontend/.env.example) to `frontend/.env`.
2. Run database migrations and start both servers:
```powershell
# Terminal 1: Apply Alembic schema (`001_mvp_core`) and start FastAPI API
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Start Vite dev server (proxies /api and /health to 127.0.0.1:8000)
cd frontend
npm run dev
```

### D. Local Docker Compose Deployment (`127.0.0.1:8080`)
1. Copy [`.env.compose.example`](.env.compose.example) to `.env.compose` and replace `POSTGRES_PASSWORD` and `JWT_SECRET_KEY` (`>= 32` random URL-safe characters).
2. Ensure `HOST_MODEL_BUNDLE_DIR` points to verified `artifacts/bundle/`, then validate and start locally:
```powershell
docker compose --env-file .env.compose config --quiet
docker compose --env-file .env.compose up -d --build
```
Access locally at `http://127.0.0.1:8080` (`postgres` and `backend` stay unexposed on the private Compose network).

---

## 5. Verification & Testing Commands

```powershell
# Python package integrity, bytecode compilation, Ruff & strict MyPy
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q backend/app backend/tests scripts src tests
.\.venv\Scripts\python.exe -m ruff check backend/app backend/tests scripts
.\.venv\Scripts\python.exe -m ruff format --check backend/app backend/tests scripts
.\.venv\Scripts\python.exe -m mypy backend/app

# Research suite (`56` tests) and backend suite (`109` tests; set DIAPREVENT_TEST_POSTGRES_URL for live PG16)
.\.venv\Scripts\python.exe -m pytest tests -v
.\.venv\Scripts\python.exe -m pytest backend/tests -v

# Frontend unit tests (`6` Vitest), TypeScript + Vite build, and Playwright desktop/mobile E2E (`4` specs)
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend run test:e2e

# Git hygiene
git diff --check
```

---

## 6. Known Operational & Research Limitations

- **Not Clinical or Production-Ready for Public Deployment:** Public deployment remains **blocked** pending external TLS ingress, production SMTP integration (currently `DeferredProductionEmailSink`), Redis-backed multi-worker rate limiting (currently single-process `InMemoryRateLimiter`), trusted-proxy client IP forwarding behind reverse proxies, automated off-host PostgreSQL backup/restore drills, monitoring/alerting, and external LLM API testing (`LLM_API_KEY` not configured on host).
- **Deferred Secondary Scope:** Five planned extension tables (`medical_reports`, `extracted_report_values`, `health_measurements`, `activity_logs`, `lifestyle_logs`) and OCR/wearables are outside the Core MVP scope.
- **License & Redistribution:** Following UCI Dataset ID `891` metadata (*"See linked dataset for licensing info"*), `data/raw/` is excluded via `.gitignore` and acquired directly from UCI.
