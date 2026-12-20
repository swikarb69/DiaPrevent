# DiaPrevent — Phase 6.6 Production Deployment & Public Launch Report

- **Document:** `reports/phase6_6_production_deployment.md`
- **Phase:** Phase 6.6 — Production Deployment & Public Launch
- **Date:** 2026-12-21
- **Deployment Baseline Commit:** `0d9c9fa0fe61291d0956dc22e01daee05b6b5c0d` (`main`)
- **Launch Status:** **`LIVE`** *(₹0/month Free-tier architecture verified end-to-end over public HTTPS)*

> [!IMPORTANT]
> DiaPrevent is deployed strictly as an **academic research and educational demonstration platform** grounded in the adult cross-sectional CDC BRFSS dataset (UCI ID `891`). It is **not** clinical diagnostic software and does **not** predict future diabetes onset.

---

## 1. Public Release & Live Deployment Endpoints

| Resource | Details / Verified Public Identifier | Plan / Monthly Cost | Status |
|---|---|---|---|
| **Frontend Static Site (`diaprevent-web`)** | `https://diaprevent-web.onrender.com` *(Render ID `srv-dck1mkugekts739mdqk0`, deploy `dep-dck1ml6gekts739mds5g`)* | Render Static Site — **Free (`₹0`)** | **`live`** |
| **Backend Docker API (`diaprevent-api`)** | `https://diaprevent-api.onrender.com` *(Render ID `srv-dck1mkugekts739mdqlg`, deploy `dep-dck1uhivcj2c73fh0d70`)* | Render Web Service — **Free (`₹0`)** | **`live`** |
| **GitHub Model Release (`v1.0.0-model-bundle`)** | `https://github.com/swikarb69/DiaPrevent/releases/tag/v1.0.0-model-bundle` | Public GitHub Release — **Free (`₹0`)** | **`published`** |
| **Model Asset URL** | `https://github.com/swikarb69/DiaPrevent/releases/download/v1.0.0-model-bundle/diaprevent-model-bundle-v1.tar.gz` | Public Asset (`241,600` bytes) | **SHA-256 Verified** |
| **Production Database (Neon)** | Neon Free Project `delicate-term-83448754` (`production`, PostgreSQL) | Neon Free — **Free (`₹0`)** | **`001_mvp_core (head)`** |
| **AI Coach Provider** | Google Gemini API (`gemini-3.5-flash-lite`) | Free Tier (`₹0`) | **`available`** |
| **Transactional Email** | Dedicated Gmail SMTP (`smtp.gmail.com:587`, STARTTLS) | Free Gmail App Password (`₹0`) | **`available`** |

- **Billing Confirmation:** Verified via Render API (`serviceDetails.plan = free`, `static_site`) — zero paid plans, zero paid trials, zero Redis add-ons, and zero billable resources created (**Total Monthly Cost: `₹0 / $0`**).

---

## 2. Verified Model Bundle & Checksums

Downloaded unauthenticated from the public GitHub Release URL both locally (`ensure_model_bundle`) and during live Render container startup (`Verified model bundle ready in /app/bundle.`):

| Artifact | Verified SHA-256 | Size |
|---|---|---|
| `diaprevent-model-bundle-v1.tar.gz` *(public archive)* | `C3070D6E287555BBAA1C68BCBEC95E7CEF82462448F985466FF1D56E7B2A0A76` | `241,600` B |
| `model.joblib` *(inside container `/app/bundle`)* | `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF` | `235,943` B |
| `run_summary.json` | `ABE4ABDA2EBCBC2F0C9554836BAE95AE50FB077A49A223E19F88DB2D62229565` | `6,618` B |
| `shap_background_100.npz` | `02A3DC3367B547A15F28F04D6E837630EDFC6A6128B3C8BA58E361F1CE2FB71A` | `2,259` B |

---

## 3. Environment Configuration & Migration Status *(Names Only)*

- **Non-Secret Render Blueprint Settings ([`render.yaml`](../render.yaml)):**
  - `APP_NAME`, `APP_ENV=production`, `APP_VERSION=0.1.0`, `API_V1_PREFIX=/api/v1`, `DEBUG=false`, `DB_ECHO=false`, `LOG_LEVEL=INFO`, `TRUSTED_PROXY_COUNT=1`, `MAX_REQUEST_BODY_BYTES=1048576`, `UVICORN_WORKERS=1`, `COOKIE_SECURE=true`, `DB_POOL_SIZE=3`, `DB_MAX_OVERFLOW=5`, `DB_POOL_TIMEOUT=30`, `DB_POOL_RECYCLE_SECONDS=300`, `MODEL_BUNDLE_DIR=/app/bundle`, `REQUIRE_MODEL_SHA256_VERIFICATION=true`, `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.5-flash-lite`, `LLM_TIMEOUT_SECONDS=15.0`, `EMAIL_PROVIDER=smtp`, `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, `SMTP_TIMEOUT_SECONDS=15.0`.
- **`sync: false` Production Variables Configured via Authenticated Render HTTPS API:**
  - `CORS_ALLOWED_ORIGINS` (`["https://diaprevent-web.onrender.com"]`)
  - `FRONTEND_BASE_URL` (`https://diaprevent-web.onrender.com`)
  - `DATABASE_URL` *(Neon pooled `-pooler` connection string — never logged or committed)*
  - `DATABASE_URL_UNPOOLED` *(Neon direct connection string for Alembic migrations — never logged or committed)*
  - `JWT_SECRET_KEY` *(freshly generated 64-byte CSPRNG key via `secrets.token_urlsafe(64)` — never printed or stored locally)*
  - `LLM_API_KEY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`
  - `MODEL_BUNDLE_DOWNLOAD_URL`, `MODEL_BUNDLE_ARCHIVE_SHA256`
- **Alembic & Database State:**
  - Verified pre-deploy Neon status: `001_mvp_core (head)`, zero pending schema changes, zero destructive DDL or data modifications.
  - Render container startup executed `alembic upgrade head` against PostgreSQL cleanly before launching single-worker Uvicorn on `$PORT` (`10000`).
- **Temporary Auth Cleanup:** Temporary Git-ignored `.env.render` used for Render API key setup was deleted immediately after operations (`ENV_RENDER_EXISTS: False`).

---

## 4. Live Public Verification Results

### A. Health, Proxy Rewrites & Production Security Hardening
- **`GET https://diaprevent-api.onrender.com/health/live` & `https://diaprevent-web.onrender.com/health/live`:** **`200 OK`** (`{"status": "alive", "service": "DiaPrevent API", "version": "0.1.0", "environment": "production"}`)
- **`GET https://diaprevent-api.onrender.com/health/ready` & `https://diaprevent-web.onrender.com/health/ready`:** **`200 OK`** (`{"status": "initialized", "app_initialized": true, "integrations": {"database": "available", "ml_inference": "available"}}`)
- **`GET https://diaprevent-api.onrender.com/health/integrations` & `https://diaprevent-web.onrender.com/health/integrations`:** **`200 OK`** (`llm_coach: {"provider": "gemini", "status": "available"}`, `email_delivery: {"provider": "smtp", "status": "available"}`)
- **OpenAPI Surface Disabled:** `/docs`, `/redoc`, and `/openapi.json` on `diaprevent-api` all return **`404 Not Found`**.
- **Frontend Security Headers (`https://diaprevent-web.onrender.com/`):** Verified live presence of `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `Cross-Origin-Opener-Policy: same-origin`, and strict `Content-Security-Policy`.
- **JS Bundle Check (`/assets/index-yBDlyrTv.js`, `275,953` bytes):** Zero source maps (`sourceMappingURL`), zero Gemini/Neon secrets exposed.

### B. Live End-to-End Integration (`https://diaprevent-web.onrender.com/api/v1/*`)
Executed with a disposable synthetic test user (zero real health data, zero outbound emails sent, and full cleanup via self-service deletion):

- **CSRF Origin Rejection (`POST /api/v1/auth/refresh` with `Origin: https://evil.example.com`):** `403 CSRF_ORIGIN_MISMATCH`
- **Synthetic User Registration (`POST /api/v1/auth/register`):** `201 Created`; refresh cookie verified with `HttpOnly`, `Secure`, `SameSite=Lax`; API `Cache-Control: no-store` & HSTS verified
- **Cookie Session Refresh (`POST /api/v1/auth/refresh` via frontend rewrite + valid `Origin`):** `200 OK`
- **Profile & 21-Feature Intake Schema (`/api/v1/profile`, `/api/v1/assessments/schema`):** `200 OK` (`eligible_for_research_ml: true`, `21` features)
- **ML Inference + Local SHAP (`POST /api/v1/assessments`):** `201 Created`, qualified tier `below_research_operating_points`, verified `artifact_sha256` (`6C96570E...`), zero `predicted_probability` field exposed, `5` top SHAP positive factors returned, dashboard summary count updated (`total_assessments: 1`)
- **AI Health Coach + Safety (`POST /api/v1/coach/conversations` + messages):** `201` conversation creation → live Gemini educational reply returned **`200 OK` with `3` public-health citations**; acute emergency prompt triggered pre-LLM short-circuit (`200 OK`, `emergency_triggered: true`)
- **Privacy Export, Logout, Login & Self-Service Cleanup:** `GET /api/v1/privacy/export` (`200 OK`, zero `password_hash`) → `POST /api/v1/auth/logout` (`204`) → `POST /api/v1/auth/login` (`200`) → `DELETE /api/v1/privacy/account` (`204 No Content`, synthetic account purged cleanly)
- **Rate Limiting (`POST /api/v1/auth/login` rapid bogus attempts):** `[401, 401, 401, 401, 401, 429]` with `Retry-After: 48`
- **Live Browser UI Verification (Chromium headless across `https://diaprevent-web.onrender.com`):** `0` console errors, `200 OK` assets, clean switching across `Sign In` / `Create Account` / `Reset Password`, all `3` registration consent checkboxes unchecked by default, signed-out `/dashboard` → `/auth` redirect verified, responsive layout clean on desktop and `390x844` mobile with zero horizontal overflow.

### C. Local Repository Verification Summary

| Check | Result | Scope / Notes |
|---|---|---|
| `ruff check backend/app backend/tests backend/scripts backend/alembic/env.py scripts` | **PASS** | `All checks passed!` |
| `ruff format --check backend/app backend/tests backend/scripts backend/alembic/env.py scripts` | **PASS** | `75 files already formatted` |
| `mypy backend/app` | **PASS** | `Success: no issues found in 50 source files` |
| `pytest backend/tests -v` | **PASS** *(3 skipped)* | **`121 passed, 0 failed, 3 skipped`** |
| `npm --prefix frontend test` | **PASS** | **`7 passed`** (`App.test.tsx`) |
| `npm --prefix frontend run build` | **PASS** | Clean `tsc -b && vite build` |
| `git ls-files "*.env*" "*secret*"` | **PASS** | Only `.env.compose.example`, `backend/.env.example`, `frontend/.env.example` tracked |

---

## 5. Operational Limitations & Security Posture

1. **Render Free-Tier Cold Starts:** `diaprevent-api` sleeps after ~15 minutes of inactivity; the first request after idle incurs a ~30–60s cold start (including verified model bundle load/SHAP initialization).
2. **Memory & Single-Worker Rate Limiter:** Render Free provides `512 MB` RAM and runs `UVICORN_WORKERS=1`; the in-memory sliding-window rate limiter resets when the container restarts or sleeps.
3. **External Quota Caps:** Gemini `gemini-3.5-flash-lite` free tier enforces RPM/RPD caps (`429` surfaces fail-closed `503 LLM_UNAVAILABLE` without storing fabricated replies); Gmail SMTP via App Password enforces Google's personal daily sending limit. *(Live password-reset email dispatch was intentionally not re-triggered during Phase 6.6 verification to avoid unsolicited outbound email; controlled STARTTLS delivery was verified in Phase 6.4 and live `/health/integrations` reports `smtp: available`.)*
4. **Scientific Non-Clinical Scope:** Predictions apply strictly to adults (`18+`) without known prediabetes/diabetes who accept explicit consents, on cross-sectional BRFSS survey features (`Diabetes_binary = 1` combines prediabetes and diabetes).

---

## 6. Rollback Procedure

- **Application / Container Rollback:** In Render Dashboard (or via `POST /v1/services/{serviceId}/deploys`), redeploy the prior known-good commit or select a previous deploy snapshot; in Git, use non-destructive `git revert <commit>` (never `git reset --hard` or force-push on `main`).
- **Model Artifact Rollback:** Update `MODEL_BUNDLE_DOWNLOAD_URL` and `MODEL_BUNDLE_ARCHIVE_SHA256` together to a prior pinned GitHub Release tag so `ensure_model_bundle.py` enforces strict SHA-256 verification before boot.
- **Database Rollback Safety:** Never drop production Neon tables directly during hotfixes; ship forward-compatible schema changes or run verified `alembic downgrade` against an isolated branch test first.
