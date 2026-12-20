# DiaPrevent — Phase 6.1 Complete Deployment Audit

- **Document:** `reports/phase6_1_deployment_audit.md`
- **Phase:** Phase 6.1 — Complete Zero-Cost Cloud Deployment Audit
- **Date:** 2026-12-20
- **Budget Constraint:** `₹0 / $0 per month` (no credit card, no paid trial, no automatic billing)
- **Target Hosting Architecture:** Render Static Site (Frontend) + Render Free Web Service (FastAPI Backend) + Neon Free PostgreSQL + Google AI Studio Gemini Free Tier + Zero-Cost HTTPS Transactional Email Provider

---

## 1. Repository & Git Baseline Verification

| Check | Verified Value |
|---|---|
| **Workspace Path** | `D:\00. GITHUB\DiaPrevent` |
| **Active Branch** | `main` |
| **Local `HEAD`** | `262c5d971352e58313a23c266ac35c37a86c1a71` |
| **`origin/main` `HEAD`** | `262c5d971352e58313a23c266ac35c37a86c1a71` (verified via OpenSSL backend) |
| **Working Tree** | Clean prior to Phase 6.1 deliverables |
| **Runtime Versions Verified (`.venv`)** | Python `3.11.15`, `psycopg 3.3.10`, `alembic 1.20.1`, `sqlalchemy 2.0.59`, `xgboost 3.2.0`, `shap 0.51.0` |

---

## 2. Official Zero-Cost Cloud Provider Verification (`₹0/month`)

All proposed cloud providers were audited against current official provider documentation before selecting architecture targets:

| Component | Provider & Tier | Verified Official Free Limits (`$0 / ₹0`, No Card) | Compatibility & Critical Caveats |
|---|---|---|---|
| **Frontend Hosting** | **Render Static Site** (Free) | `$0/mo`; `5 GB` outbound bandwidth/mo, `500` build mins/mo, `2` custom domains, global CDN, automatic TLS/HTTPS, **does not spin down** | **No Nginx container:** Security headers from `frontend/nginx-security-headers.conf` are bypassed unless mirrored in Render `headers:` rules. Redirect/rewrite rules needed for SPA fallback (`/* -> /index.html`) and same-origin API proxy (`/api/*`). |
| **Backend Runtime** | **Render Free Web Service** | `$0/mo`; `512 MB` RAM, ~`0.1` shared CPU, `750` instance hours/mo, sleeps after **`15 min` idle** (~`30–60s` cold start), **no persistent disk** | **Critical constraints found:** (1) Injects `$PORT` (default `10000`), whereas `backend/Dockerfile` hardcodes `8000`; (2) `preDeployCommand` requires a paid plan, so Alembic migrations cannot run in a Render pre-deploy hook; (3) Ephemeral filesystem has no `./artifacts/bundle` because `artifacts/` is in `.gitignore`/`.dockerignore`; (4) Observed baseline WorkingSet RAM is **`269.6 MB`**, forcing strict `--workers 1`. |
| **Database** | **Neon PostgreSQL Free** | `$0/mo`, no card; `100 CU-hours/mo`, `1 GB` storage/project, `5 GB` egress, `10` branches, scales to zero after **`5 min` idle** | Compatible with SQLAlchemy 2.0 + `psycopg[binary]` (`postgresql+psycopg://`), SSL required (`sslmode=require`), `UUID`, `JSONB` (used by `assessments` and `audit_events`), and Alembic `001_mvp_core`. Cold-wake takes ~1–2s and pool idle disconnects rely on `pool_pre_ping=True`. |
| **Redis / Rate Store** | **Upstash Redis Free** *(Evaluated — Optional)* | `$0/mo`, no card; `250 MB` RAM, `500,000` commands/mo, `10 GB` bandwidth | **Not genuinely required** while Render Free runs `--workers 1` (`InMemoryRateLimiter` protects the single worker, though sliding-window counters reset on 15-min cold restarts). Keeping `InMemoryRateLimiter` avoids external network latency/failure modes on `512 MB` Free RAM unless multi-worker scaling is later adopted. |
| **AI Health Coach** | **Gemini API (Google AI Studio Free Tier)** | `$0/mo`, no card; free flash/flash-lite models; project-level RPM, TPM, and RPD (~`1,500` RPD baseline; exact quota shown per project in AI Studio) | **Two critical findings:** (1) `llm_client.py` defaults to `gemini-2.5-flash`, which official docs note as deprecated/auto-rerouted (`gemini-3.5-flash-lite` / `gemini-3.8-flash` current); must verify live accessible model via `LLM_MODEL`; (2) Free tier prompts may be used for Google model improvement — existing `coach_safety.py` PII minimization + synthetic demonstration policy are mandatory. |
| **Transactional Email** | **Resend Free** vs **Brevo Free** | **Resend Free:** `3,000/mo`, `100/day`, `$0/mo`, HTTPS REST API. **Brevo Free:** `300/day`, `$0/mo`, HTTPS REST API & SMTP | **Critical Resend limitation:** Without a verified custom DNS domain, `onboarding@resend.dev` can **only deliver to the Resend account owner's own email** (`403` for other recipients). **Brevo Free** permits single verified sender testing without a custom domain (with webmail DMARC deliverability caveats). HTTPS API (`443`) avoids free-tier outbound SMTP port blocks. |

---

## 3. Codebase-by-Codebase Audit Findings

### 3.1 Containers, Compose & Nginx
- [`backend/Dockerfile`](../backend/Dockerfile): Runs non-root user `diaprevent` (`10001:10001`), copies `requirements.txt`, `app`, `alembic`, `alembic.ini`.
  - **Gap 1 (`PORT`):** Line 31 runs `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]`. Render injects `PORT` (default `10000`) and probes that port; `Dockerfile` must bind `--port ${PORT:-8000}`.
  - **Gap 2 (Bundle missing in Render image):** `.dockerignore` excludes `data/`, `artifacts/`, and `src/`. Local Compose mounts `./artifacts/bundle:/app/bundle:ro`, which Render Free Web Service does not support. Phase 6.6 must supply a SHA-256-verified download/bootstrap step (keeping raw dataset and `model.joblib` uncommitted in `.gitignore`).
  - **Gap 3 (Alembic migrations on Free tier):** `preDeployCommand` is paid-only on Render; startup must run `alembic upgrade head` idempotently before `exec uvicorn ...` (safe because Render Free is strictly single-instance `--workers 1`).
- [`frontend/Dockerfile`](../frontend/Dockerfile), [`frontend/nginx.conf`](../frontend/nginx.conf), [`frontend/nginx-security-headers.conf`](../frontend/nginx-security-headers.conf): Used cleanly for Docker Compose (`docker-compose.yml`), **not** executed on Render Static Site. Render Static Site requires mirroring all `6` security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Content-Security-Policy`) plus `Cache-Control` via `render.yaml` / Dashboard headers.

### 3.2 Environment Variables & Configuration (`backend/app/core/config.py`)
- `Settings` enforces strict validation in `staging`/`production`: explicit `>=32`-char `JWT_SECRET_KEY` (rejecting placeholders), `COOKIE_SECURE=true`, `DEBUG=false`, `DB_ECHO=false`, no `'*'` in `CORS_ALLOWED_ORIGINS`, explicit PostgreSQL `DATABASE_URL` (blocks SQLite in `production`), auto-normalizing `postgresql://` or `postgres://` to `postgresql+psycopg://`.
- **Gap 4 (Missing Email Provider & Trusted Proxy env settings):** `Settings` currently has zero SMTP/HTTPS email provider variables (`EMAIL_PROVIDER`, `EMAIL_API_KEY`, `EMAIL_FROM_ADDRESS`, etc.) and zero trusted reverse-proxy settings (`TRUSTED_PROXY_HEADERS` / hop count).

### 3.3 Frontend API Configuration & Cross-Site Cookies (`.onrender.com` PSL Issue)
- [`frontend/src/api/client.ts`](../frontend/src/api/client.ts): Uses `VITE_API_BASE_URL` prefix (empty `""` for same-origin) and sends `credentials: "include"` on every `fetch`.
- [`backend/app/api/routes/auth.py`](../backend/app/api/routes/auth.py): `_set_refresh_cookie` sets `httponly=True, secure=bool(settings.COOKIE_SECURE), samesite="lax", path=f"{API_V1_PREFIX}/auth"`.
- **Gap 5 (`.onrender.com` Public Suffix List Blocking Cross-Site Cookies):** `onrender.com` is on the Public Suffix List, so browsers treat `<frontend>.onrender.com` and `<backend>.onrender.com` as separate top-level sites. Calling `<backend>.onrender.com` directly via `VITE_API_BASE_URL` causes browsers to **drop `SameSite=Lax` refresh cookies**, breaking session restoration (`AuthContext.tsx` `useEffect` `/auth/refresh`) and logout.
- **Required Design Strategy for Phase 6.5/6.6:** Configure **Render Static Site Rewrite Proxy rules** (`/api/* -> https://<backend>.onrender.com/api/*`, `/health/* -> https://<backend>.onrender.com/health/*`, `/* -> /index.html`) with `VITE_API_BASE_URL=""` so the browser sees strictly **same-origin** requests (`SameSite=Lax` and `connect-src 'self'` CSP remain intact). Live cookie/header forwarding on Render Static Site rewrites must be verified empirically in Phase 6.7! *(If Render CDN strips `Set-Cookie` on static external rewrites, fallback options are custom subdomain DNS or serving the built SPA from the single FastAPI service.)*

### 3.4 FastAPI Startup, Health Checks & Swagger Protection (`backend/app/main.py`, `health.py`)
- `docs_url`, `redoc_url`, and `openapi_url` are automatically `None` when `APP_ENV == "production"`.
- `/health/live` checks process liveness (`200 alive`) without touching PostgreSQL (safe for Render health probe without unnecessarily waking Neon if idle, though `/health/ready` checks PostgreSQL `SELECT 1` + `MLInferenceService.readiness_state`).
- `MLInferenceService` loads at startup cleanly and sets `readiness_state` (`not_configured` / `available` / `unavailable`) fail-closed.

### 3.5 Database Models, Migrations & Neon Pooling
- Migration [`001_mvp_core_mvp_core.py`](../backend/alembic/versions/001_mvp_core_mvp_core.py) creates all `10` MVP tables using portable `sa.Uuid()`, `postgresql.JSONB().with_variant(sa.JSON(), 'sqlite')`, lowercase functional email index `uq_users_email_lower`, and cascading delete/anonymizing `audit_events` FKs (`ON DELETE SET NULL`).
- `DatabaseManager` uses `pool_pre_ping=True`, `DB_POOL_SIZE=5`, `DB_MAX_OVERFLOW=10`, `DB_POOL_TIMEOUT=30`. Tuning `DB_POOL_SIZE=3`, `DB_MAX_OVERFLOW=5` and adding `pool_recycle=300` (Phase 6.3) improves resilience against Neon's 5-minute idle compute suspension.

### 3.6 Rate Limiting & Trusted Proxies (`backend/app/core/rate_limit.py`)
- **Gap 6 (Reverse-Proxy IP Collapse):** `extract_client_ip` reads `request.client.host` directly. Behind Render's reverse proxy / static rewrite proxy, `request.client.host` is Render's internal edge IP, causing all demo users/evaluators to collide in one `5/min` rate-limit bucket and hashing identical proxy IPs in `audit_events`. Phase 6.5 must implement strict opt-in trusted proxy IP extraction (`X-Forwarded-For` rightmost-untrusted-hop parsing only when explicitly enabled for cloud proxy deployments).

### 3.7 Password Reset (`backend/app/services/password_reset_service.py`)
- **Gap 7 (`DeferredProductionEmailSink`):** Line 101 selects `DeferredProductionEmailSink` whenever `APP_ENV not in ("development", "test")`, emitting zero real emails. Phase 6.2/6.4 must add a safe HTTPS API transactional email adapter (supporting Resend / Brevo) with zero token logging, fail-safe error handling, and sender verification.

### 3.8 ML Bundle Size, RAM Budget & SHAP (`ml_service.py`, `bootstrap_model_bundle.py`)
- Verified local bundle total size: **`245,697` bytes** (`model.joblib` = `235,943` B, `run_summary.json` = `6,618` B, `shap_background_100.npz` = `2,259` B, `bundle_manifest.json` = `877` B).
- Verified single-process Python + FastAPI + XGBoost + SHAP startup memory footprint: **`269.6 MB` WorkingSet**. This fits within Render Free Web Service's **`512 MB` RAM** limit strictly with **`--workers 1`** (`~242 MB` headroom).

### 3.9 AI Coach Provider & Storage Assumptions
- `GeminiLLMClient` uses synchronous `httpx.post` (`timeout=15.0s`, no retry loop) against `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` with `x-goog-api-key`, pre-LLM emergency detection, PII-minimized prompts, static RAG citations, and post-LLM regex verification (`coach_safety.py`).
- Background tasks & file storage: No Celery/RQ queues and no runtime file upload directories exist on disk (`U5` deferred OCR), making stateless Render containers compatible without persistent volume storage.

---

## 4. Phase 6.1 Summary of Actionable Blockers & Required Fixes

| ID | Finding | Severity | Target Phase |
|---|---|---|---|
| **B1** | `DeferredProductionEmailSink` sends zero real reset emails in `staging`/`production` | **High** (Blocks real password reset) | **Phase 6.2 / 6.4** |
| **B2** | `.onrender.com` PSL breaks cross-site `SameSite=Lax` cookies unless using Render Static Site Rewrite (`/api/*`) + same-origin proxy (or custom domain) | **High** (Blocks session refresh/logout) | **Phase 6.5 / 6.6 / 6.7** |
| **B3** | `artifacts/bundle/` is excluded by `.gitignore`/`.dockerignore` and Render Free has no persistent disk | **High** (Blocks ML `/health/ready` & assessments) | **Phase 6.6** |
| **B4** | `backend/Dockerfile` hardcodes `--port 8000` instead of `${PORT:-8000}` and needs idempotent startup `alembic upgrade head` (paid-only `preDeployCommand`) | **High** (Blocks Render boot/migrations) | **Phase 6.6** |
| **B5** | `extract_client_ip` collapses all Render users behind reverse-proxy IP without trusted-proxy config | **Medium** (Rate-limit collision) | **Phase 6.5** |
| **B6** | Render Static Site bypasses `frontend/nginx-security-headers.conf`; headers must be added in Render config | **Medium** (Browser security headers/CSP) | **Phase 6.5 / 6.6** |
| **B7** | Default Gemini model (`gemini-2.5-flash`) deprecated per Dec 2026 docs; must confirm active free-tier model against live account | **Medium** (Live AI Coach compatibility) | **Phase 6.2 / 6.4** |

No secrets, user accounts, or external cloud resources were created during Phase 6.1. Phase 6.1 audit is **COMPLETE**.
