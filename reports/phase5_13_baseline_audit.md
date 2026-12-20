# DiaPrevent — Phase 5.13 Baseline & Repository Audit

**Document:** `reports/phase5_13_baseline_audit.md`  
**Phase:** Phase 5.13 — Final Release, Deployment Readiness & Complete Project Handover (`Stage 1 & Stage 2`)  
**Date:** 2026-12-20  
**Repository Path:** `D:\00. GITHUB\DiaPrevent`  
**Remote URL:** `https://github.com/swikarb69/DiaPrevent.git`

---

## 1. Git & Workspace Baseline State

| Check | Exact Observed Value |
|---|---|
| **Active Branch** | `main` |
| **Local `HEAD`** | `170d9e9891cced0176782449c249ffdaa36aa464` (`docs: finalize phase 5.12 verification`) |
| **`origin/main` `HEAD`** | `170d9e9891cced0176782449c249ffdaa36aa464` (exact match; verified via `git -c http.sslBackend=openssl -c http.version=HTTP/1.1 ls-remote origin refs/heads/main`) |
| **Working Tree Status** | Clean (`## main...origin/main`; zero modified or untracked tracked-scope files) |
| **Recent History (`git log -10 --oneline`)** | `170d9e9`, `d896292`, `9741339`, `27bc682`, `47ed1cf`, `22d42a0` (Phase 5.12); `2f67e99`, `ae318b5`, `7c8b8be`, `e4d7486` (Phase 5.11) |
| **`.gitignore` Secret & Artifact Protection** | Excludes `.venv/`, `data/raw/`, `data/processed/`, `artifacts/`, `*.joblib`, `*.pkl`, `.env`, `.env.*` (allowing `!.env.compose.example`, `!backend/.env.example`, `!frontend/.env.example`), `*.pem`, `*.key`, `*credentials*.json`, `*secret*`, `node_modules/` |
| **`.dockerignore` Build Hygiene** | Excludes `.git/`, `.github/`, `.venv/`, caches, `.env*`, `*.db`/`*.sqlite*`, `data/`, `artifacts/`, `reports/`, `docs/`, `notebooks/`, `frontend/node_modules/`, `frontend/dist/` |

---

## 2. Inventory of Existing Release, Research, Backend & Frontend Artifacts

- **Research & Publication (`src/`, `notebooks/`, `reports/`, `docs/research/`):**
  - Acquisition (`src/data/acquire_dataset.py`), preprocessing/Dual-Control splitting (`src/data/`), `LogisticRegression`, `RandomForest`, `XGBoost` runners (`src/models/`), paired bootstrap/Holm/McNemar comparison, native calibration & SHAP (`src/evaluation/`), EDA notebook (`notebooks/01_dataset_exploration.ipynb`), academic paper (`docs/research/diaprevent_research_paper.md`), verified DOCX (`3,046,022` bytes) & 27-page PDF (`3,878,373` bytes), `12` tracked PNG figures (`docs/research/figures/`), and `docs/research/reproducibility_and_methodology_guide.md`.
  - Local gitignored raw dataset (`data/raw/diabetes_health_indicators.csv`) SHA-256: `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`.
  - Local gitignored model bundle (`artifacts/bundle/model.joblib`) SHA-256: `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`.
- **Architecture & Application (`docs/architecture/`, `backend/`, `frontend/`, `scripts/`):**
  - Seven Phase 4 architecture specs (`docs/architecture/`).
  - Modular FastAPI backend (`backend/app/`) with SQLAlchemy 2.0 ORM (`10` MVP tables) + Alembic (`001_mvp_core`), Argon2id + HS256 JWT + `HttpOnly` refresh rotation, consent ledger, server-side cohort/consent gating, SHA-256 verified ML & SHAP (`ml_service.py`), retrieval-augmented AI Coach safety guardrails (`coach_safety.py`, `rag_service.py`), and `scripts/bootstrap_model_bundle.py`.
  - React 18 + TypeScript + Vite + Tailwind CSS SPA (`frontend/`), Vitest suite, and Playwright desktop/mobile E2E spec (`frontend/e2e/mvp.spec.ts`).
- **Infrastructure & CI (`docker-compose.yml`, `Dockerfile`s, `nginx*.conf`, `.github/workflows/ci.yml`):**
  - Multi-service `docker-compose.yml` (`postgres:16-alpine` + `migrate` + `backend` + unprivileged `nginx:1.27-alpine` on `127.0.0.1:${FRONTEND_PORT:-8080}:8080`).
  - GitHub Actions CI (`.github/workflows/ci.yml`) automating backend Ruff/MyPy/PostgreSQL 16 tests and frontend Vitest/build checks.

---

## 3. Repository & Product Audit Findings (`Stage 2`)

- **Broken Links Check (`31` inspected Markdown docs across root, `backend/`, `frontend/`, `docs/`, `reports/`):** `0` broken relative links.
- **Dependencies & Environment Templates:** `requirements.txt`, `backend/requirements.txt`, `frontend/package.json`, `frontend/package-lock.json`, `pyproject.toml`, `.env.compose.example`, `backend/.env.example`, and `frontend/.env.example` all present.
- **Genuine Minor Gaps Identified for Phase 5.13 Resolution:**
  1. **`.env.compose.example` Comment Inaccuracy:** Line 24 refers to `` (`model.joblib` + `manifest.json`) `` rather than the actual verified runtime bundle files (`model.joblib`, `run_summary.json`, `bundle_manifest.json`, `shap_background_100.npz`). Fixed in Stage 2.
  2. **Root `README.md` Coverage:** Needs a comprehensive release-grade update integrating Phase 5.12 paper links (`docs/research/`), Phase 5.13 handover materials (`docs/handover/`), Docker Compose instructions, PostgreSQL migration guidance, and all 22 documented release topics without referencing stale Phase 1 phrasing or missing setup context.
  3. **Missing Handover & Release Readiness Artifacts:** `docs/handover/` (`demo_guide.md`, `DiaPrevent_Project_Presentation.pptx`, `viva_questions_and_answers.md`, `final_handover_checklist.md`), `reports/phase5_13_deployment_readiness_audit.md`, and `reports/phase5_13_final_handover_report.md` do not exist yet and will be created in Stages 4–7.
  4. **Known Operational/Research Limitations Preserved Transparently:** Deferred SMTP transport (`DeferredProductionEmailSink` in staging/production), process-local `InMemoryRateLimiter`, direct `request.client.host` without trusted-proxy parsing behind proxies, no configured live `LLM_API_KEY` on host, unrelated host container `agentforge-app` occupying port `8000` (avoided cleanly via isolated ports/containers), and `python-pptx` not included in the project `.venv` (will be used in an isolated scratch virtualenv if needed so `.venv` and `requirements.txt` remain unaltered).
