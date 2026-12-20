# DiaPrevent — Phase 6.2 Production Configuration & Integration Foundation Report

- **Document:** `reports/phase6_2_production_configuration_report.md`
- **Phase:** Phase 6.2 — Production Configuration and Integration Foundation
- **Date:** 2026-12-20
- **Baseline Commit:** `29d3a680fe7a7404c217556d350de89540630d55`
- **Phase Status:** **`COMPLETE`** *(code, Docker, Render blueprint, and unit/contract tests complete; external credentials remain intentionally unconfigured until user setup in Phases 6.3–6.6)*

---

## 1. Work Completed

### A. Configurable TLS-Verified SMTP Password-Reset Adapter
- Updated [`backend/app/core/config.py`](../backend/app/core/config.py):
  - Added `EMAIL_PROVIDER` (`auto`, `disabled`, `dev`, `smtp`), `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` (`SecretStr`), `SMTP_FROM_EMAIL`, `SMTP_USE_TLS`, `SMTP_TIMEOUT_SECONDS`, and `FRONTEND_BASE_URL`.
  - Disallowed `EMAIL_PROVIDER='dev'` and plaintext `SMTP_USE_TLS=False` in `staging`/`production`.
  - Added `DB_POOL_RECYCLE_SECONDS` (`300s` default) passed to `create_db_engine(...)` in [`backend/app/db/session.py`](../backend/app/db/session.py) for serverless PostgreSQL (Neon) auto-suspend reconnect resilience.
- Updated [`backend/app/services/password_reset_service.py`](../backend/app/services/password_reset_service.py):
  - Implemented `SmtpEmailTransport` supporting STARTTLS (port `587`, e.g., `smtp.gmail.com`) and implicit TLS (port `465`) with `_build_verified_ssl_context()` (strict certificate verification via `ssl.create_default_context()` and verified `certifi.where()` fallback if Windows CA enumeration raises `ssl.SSLError`).
  - Built clear reset messages containing optional clickable URLs (`{FRONTEND_BASE_URL}/auth?mode=reset&token=...`), single-use raw token fallback, expiry notice, and zero token/secret logging.
  - Preserved fail-safe disabled behavior (`DeferredProductionEmailSink`) when credentials are missing or `EMAIL_PROVIDER='disabled'`.
  - Ensured failed SMTP dispatch immediately invalidates the newly created reset row (`used_at`), logs an anonymized `password_reset_delivery_failed` audit event, and returns `503 EMAIL_DELIVERY_UNAVAILABLE` rather than pretending delivery succeeded.
- Updated [`backend/app/core/logging.py`](../backend/app/core/logging.py): added `"smtp_username"` to `SENSITIVE_KEY_MARKERS` alongside existing `"password"`, `"secret"`, `"token"`, `"api_key"`, and `"email"` redaction.
- Updated [`frontend/src/pages/AuthPage.tsx`](../frontend/src/pages/AuthPage.tsx): added `useSearchParams` handling so `?mode=reset&token=...` opens the confirmation form directly while immediately stripping query parameters from the URL bar into React memory (`setSearchParams({}, { replace: true })`).

### B. Gemini API Integration Hardening & `/health/integrations`
- Updated [`backend/app/services/llm_client.py`](../backend/app/services/llm_client.py):
  - Verified Google AI Studio deprecation guidance (`gemini-2.5-flash` deprecated/rerouted) and set configurable `DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"` (overridable via `LLM_MODEL`).
  - Hardened `GeminiLLMClient.generate(...)`: bounded retry (at most `1` retry) strictly for transient transport errors or `502`/`503`/`504`, zero retry on `429` quota exhaustion (returns explicit `503 LLM_UNAVAILABLE` cooldown notice), safe candidate parsing, and zero API-key logging.
- Updated [`backend/app/schemas/health.py`](../backend/app/schemas/health.py) and [`backend/app/api/routes/health.py`](../backend/app/api/routes/health.py):
  - Preserved `/health/live` and `/health/ready` contracts cleanly while adding `GET /health/integrations` reporting non-secret states for `database`, `ml_inference`, `llm_coach`, and `email_delivery`.

### C. Fail-Closed Verified Model Bundle Deployment Preparation
- Created [`backend/scripts/ensure_model_bundle.py`](../backend/scripts/ensure_model_bundle.py):
  - Verifies pinned SHA-256 checksums (`model.joblib` `6C96570E...76EAAEF`, `run_summary.json` `ABE4ABDA...2229565`, `shap_background_100.npz` `02A3DC33...FB71A`) and `bundle_manifest.json`.
  - When local bundle files are absent and `MODEL_BUNDLE_DOWNLOAD_URL` (`https://` only) is configured, downloads over TLS (`verify=True`), checks archive size cap (`25 MB`) and optional `MODEL_BUNDLE_ARCHIVE_SHA256`, extracts regular bundle files safely without path traversal, verifies all pinned inner SHA-256 digests in a temporary directory, and atomically promotes to `MODEL_BUNDLE_DIR`.
- Updated [`scripts/bootstrap_model_bundle.py`](../scripts/bootstrap_model_bundle.py) with `--package-tar` to package a verified tarball without committing large binaries to Git.
  - Verified local packaged tarball (`241,600` bytes) SHA-256: `C3070D6E287555BBAA1C68BCBEC95E7CEF82462448F985466FF1D56E7B2A0A76`.

### D. Render Deployment Configuration & Container Entrypoint
- Created [`backend/scripts/start.sh`](../backend/scripts/start.sh) and updated [`backend/Dockerfile`](../backend/Dockerfile):
  - Supports dynamic `$PORT` (`${PORT:-8000}`), single-worker `--workers "${UVICORN_WORKERS:-1}"` (`269.6 MB` WorkingSet verified inside Render Free `512 MB` RAM ceiling), startup `ensure_model_bundle.py` check (failing closed on `/health/ready` if unavailable), and idempotent startup `alembic upgrade head` (necessary because Render `preDeployCommand` is paid-only).
- Created [`render.yaml`](../render.yaml):
  - Defines `diaprevent-api` (`plan: free`, `runtime: docker`, `healthCheckPath: /health/live`, non-secret env vars + `sync: false` secret slots) and `diaprevent-web` (Render Static Site with mirrored security headers, CSP, cache policies, `/api/*` + `/health/*` backend rewrites, and `/* -> /index.html` SPA fallback).
- Updated [`backend/.env.example`](../backend/.env.example) documenting every new variable with placeholders only.

---

## 2. Classification of Environment Variables (`Phase 6.2`)

| Classification | Environment Variables | Handling Rule |
|---|---|---|
| **A. Frontend Public Config** | `VITE_API_BASE_URL` | Set `""` (empty) on Render Static Site when using same-origin `/api/*` rewrite. Zero secrets allowed. |
| **B. Backend Secrets (`sync: false`)** | `DATABASE_URL`, `JWT_SECRET_KEY`, `LLM_API_KEY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | Entered strictly inside Render Dashboard or local gitignored `.env`. Never committed or printed. |
| **C. Public / Infrastructure Config** | `APP_NAME`, `APP_ENV`, `APP_VERSION`, `API_V1_PREFIX`, `DEBUG`, `DB_ECHO`, `LOG_LEVEL`, `UVICORN_WORKERS`, `COOKIE_SECURE`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE_SECONDS`, `CORS_ALLOWED_ORIGINS`, `FRONTEND_BASE_URL`, `MODEL_BUNDLE_DIR`, `MODEL_BUNDLE_DOWNLOAD_URL`, `MODEL_BUNDLE_ARCHIVE_SHA256`, `REQUIRE_MODEL_SHA256_VERIFICATION`, `LLM_PROVIDER`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`, `EMAIL_PROVIDER`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, `SMTP_TIMEOUT_SECONDS` | Non-secret platform/runtime configuration validated at boot via Pydantic `Settings`. |

---

## 3. Automated Tests & Verification Executed

| Check / Command | Outcome | Counts & Scope |
|---|---|---|
| `.\.venv\Scripts\python.exe -m ruff check backend/app backend/tests backend/scripts scripts` | PASS | `All checks passed!` |
| `.\.venv\Scripts\python.exe -m ruff format --check backend/app backend/tests backend/scripts scripts` | PASS | `74 files already formatted` |
| `.\.venv\Scripts\python.exe -m mypy backend/app` | PASS | `Success: no issues found in 50 source files` |
| `.\.venv\Scripts\python.exe -m pytest backend/tests -v` | PASS *(3 skipped)* | **`118 passed, 3 skipped`** (`test_live_external_llm_provider_e2e` skipped — live key unset; `test_postgresql_disposable_migration_lifecycle` & `test_postgresql_16_full_mvp_workflows_types_and_concurrency` skipped — `DIAPREVENT_TEST_POSTGRES_URL` deferred to Phase 6.3) |
| `npm --prefix frontend test` | PASS | `6 passed` (`App.test.tsx`, `3.87s`) |
| `npm --prefix frontend run build` | PASS | `tsc -b && vite build` clean (`3.59s`, `dist/assets/index-BvKuMxFi.js`, `258.95 kB`) |
| `.\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py --package-tar ...` | PASS | Verified bundle archive packaged cleanly (`241,600` bytes, SHA-256 `C3070D6E...7B2A0A76`) |
| `.\.venv\Scripts\python.exe -m pip check` | PASS | `No broken requirements found.` |

---

## 4. Security Findings & Remediations

1. **Windows SSL Context Defect Caught by Tests:** Anaconda Python 3.11 on Windows raised `ssl.SSLError: [ASN1: NOT_ENOUGH_DATA]` on `ssl.create_default_context()` inside unit tests. Fixed via `_build_verified_ssl_context()` falling back strictly to `certifi.where()` Mozilla CA roots (zero certificate-verification bypass).
2. **Failed SMTP Dispatch Token Cleanup:** Added atomic `reset_row.used_at` invalidation + audit failure logging + `503 EMAIL_DELIVERY_UNAVAILABLE` if real SMTP fails so undelivered tokens cannot linger and callers never receive a false delivery confirmation.
3. **Reset Link Query Parameter Stripping:** `AuthPage.tsx` reads `?mode=reset&token=...` into React state and clears the URL bar immediately via `setSearchParams({}, { replace: true })` to prevent token leakage in browser history or `Referer` headers.
4. **Remaining Cloud Dependencies (Pending User Actions for Phases 6.3–6.6):** External Neon PostgreSQL provisioning (`DATABASE_URL`), Google AI Studio API key (`LLM_API_KEY`), dedicated Gmail App Password (`SMTP_*`), verified GitHub Release upload for `diaprevent-model-bundle-v1.tar.gz`, and Render Free hosting setup.
