# DiaPrevent — Phase 5.9.1: Environment & Infrastructure Audit

**Date:** 2026-12-19  
**Branch:** `main`  
**Verified Baseline Commit:** `47833134302c7eb8d7eeece4a42be8665e5aad39` (`docs(release): document reproducible MVP verification`)  
**Remote Sync:** `HEAD == origin/main` (working tree clean)

---

## 1. Verified Host Runtimes & Tooling

| Component | Observed Version / Status | Notes |
|---|---|---|
| Python Runtime | `Python 3.11.15` (`.venv\Scripts\python.exe`) | Isolated project virtual environment; `pip check` clean |
| Node.js / npm | `v24.16.0` / `11.13.0` | Installed globally; frontend `package-lock.json` present |
| Static Tooling | `ruff 0.17.8`, `mypy 2.5.0`, `tsc` (`~5.6.3`), `vitest` (`2.1.9`) | Configured via `pyproject.toml`, `tsconfig.app.json`, `vite.config.ts` |
| ML Bundle | `artifacts/bundle/` | Verified `model.joblib` (`6C96570E...`), `run_summary.json` (`ABE4ABDA...`), `shap_background_100.npz` (`b56ab3af...`) |
| Raw Dataset | `data/raw/diabetes_health_indicators.csv` | SHA-256 unchanged (`5449F01A...`); ignored by Git |
| Docker CLI | Installed (`DockerDesktop\resources\bin\docker.exe`, Client `29.9.3`) | Engine daemon (`//./pipe/dockerDesktopLinuxEngine`) not running |
| Local PostgreSQL Service | Not installed / not running | No `*postgres*` Windows service present |

---

## 2. Environment Variables, Secrets & Git Tracking Hygiene

- **Git Tracking Audit (`git ls-files`):** Zero `.env`, `.db`, `.sqlite`, `.joblib`, `.csv`, secret, or credential files are tracked in Git.
- **`.gitignore` Coverage:** Excludes `.venv/`, `data/`, `artifacts/`, `*.joblib`, `*.pkl`, `.env`, `.env.*`, `node_modules/`, `*.tsbuildinfo`, while allowing `backend/.env.example` and `frontend/.env.example`.
- **Host Environment Inspection (existence check only, zero secret values printed):**
  - `DATABASE_URL`: Unset
  - `DIAPREVENT_TEST_POSTGRES_URL`: Unset
  - `LLM_PROVIDER` / `LLM_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY`: Unset
  - `MODEL_BUNDLE_DIR`: Unset (runtime tests pass path explicitly; `.env` does not exist on disk)
  - `JWT_SECRET_KEY`: Unset (development/test generates ephemeral in-memory random keys; staging/production require `>= 32` characters)

---

## 3. Existing Configuration & Infrastructure Capabilities

- **Backend Configuration (`backend/app/core/config.py`):**
  - Validates `APP_ENV`, `API_V1_PREFIX`, `CORS_ALLOWED_ORIGINS`, `DATABASE_URL` (SQLite or PostgreSQL), and `JWT_SECRET_KEY` (rejects placeholders and keys `< 32` chars).
  - Enforces production-mode rules (`APP_ENV=production` rejects `DEBUG=True`, `DB_ECHO=True`, `COOKIE_SECURE=False`, wildcard `*` CORS origins, SQLite `DATABASE_URL`, and unset `JWT_SECRET_KEY`).
  - Disables `/docs` and `/redoc` automatically when `APP_ENV="production"`.
- **Health & Logging (`backend/app/api/routes/health.py`, `logging.py`):**
  - `/health/live` operates independently of database/model readiness.
  - `/health/ready` checks actual DB connectivity and verified ML bundle state (`503` if configured integration is unavailable) without returning credentials, stack traces, or paths.
  - Structured JSON logger masks sensitive keys (`password`, `secret`, `token`, `api_key`, `authorization`, `cookie`, `database_url`, `email`, `inputs_json`, `coach_messages`).
- **Alembic Migrations (`backend/alembic/env.py`, `001_mvp_core_mvp_core.py`):**
  - Dynamically resolves `DATABASE_URL` via Settings/`-x db_url=...` with `compare_type=True` and PostgreSQL `JSONB`/`UUID`/`TIMESTAMPTZ` + SQLite `JSON` compatibility.

---

## 4. Missing Infrastructure, Blockers & Risks Identified

1. **Live PostgreSQL 16 Blocker (High):** Docker Desktop Linux engine is not running and no local PostgreSQL service exists, leaving live PostgreSQL 16 execution unverified.
2. **External AI Provider Credentials Blocker (Medium):** No real `LLM_API_KEY` (`OPENAI_API_KEY` / `GEMINI_API_KEY`) is configured, preventing live external LLM verification.
3. **Browser E2E Runner Missing (High):** No Playwright browser test harness or headless browser binary exists on `PATH`; frontend UI has only JSDOM/Testing Library unit coverage.
4. **Deployment Packaging & CI Absence (Medium):** Repository currently lacks:
   - Production `Dockerfile`s for `backend` and `frontend` + `.dockerignore`
   - Staging/validation `docker-compose.yml` (with isolated PostgreSQL 16 service and health checks)
   - Automated `.github/workflows/*.yml` CI verification workflow
5. **Security / Hardening Items to Audit in Stage 5.9.5 (Medium):**
   - `npm --prefix frontend audit` detected `8` vulnerability advisories (`3 critical, 1 high, 4 moderate`); requires triage (`--omit=dev` vs devDependencies) and safe remediation where applicable.
   - `frontend/index.html` static CSP currently sets `connect-src 'self' http://127.0.0.1:8000 http://localhost:8000`; production nginx/proxy config must enforce HTTPS/same-origin CSP headers cleanly.
   - Backend CORS/TrustedHost & security response headers (`X-Content-Type-Options`, `Referrer-Policy`, `Cache-Control: no-store` on auth/sensitive endpoints) should be audited in Stage 5.9.5.
   - `InMemoryRateLimiter` (single-process) and `DeferredProductionEmailSink` (deferred SMTP) must remain explicitly documented as pre-production scaling constraints.

---

## 5. Recommended Phase 5.9 Execution Plan

1. **5.9.2:** Build dedicated PostgreSQL 16 workflow integration suite (`pytest -m postgresql`), attempt Docker Engine detection, execute if available, or document exact blocker + user bootstrap commands.
2. **5.9.3:** Audit/harden `llm_client.py` (timeout, malformed payload, upstream HTTP `429`/`5xx`, PII minimization), verify fail-closed safety, execute live provider call only if key exists or record exact missing configuration.
3. **5.9.4:** Install `@playwright/test` + Chromium in `frontend/`, write real browser E2E suite across desktop + mobile viewports covering auth, eligibility cohorts, 21-item assessment, SHAP/results, dashboard, AI Coach, settings, and accessibility.
4. **5.9.5:** Run full security & dependency audit (`npm audit`, Python vulnerability scan, HTTP header hardening, CORS/CSP/TrustedHost/rate-limit/error-handling checks), fix verified findings safely.
5. **5.9.6:** Add non-root `backend/Dockerfile`, `frontend/Dockerfile` + nginx reverse-proxy SPA config, `docker-compose.yml`, `.github/workflows/ci.yml`, and deployment/rollback/backup/monitoring runbooks.
6. **5.9.7:** Execute complete release-readiness verification, verify research SHA-256 checksums, push atomic commits, and produce final readiness classification.
