# DiaPrevent Phase 5.9 — Stage 5.9.6: Deployment Configuration & Release Preparation

**Date:** 2026-12-19  
**Repository:** `D:\00. GITHUB\DiaPrevent` (`main`)

---

## 1. Deployment Architecture Overview

DiaPrevent deploys as a clean 3-runtime modular monolith container stack defined in [docker-compose.yml](../../docker-compose.yml), fronted by a reverse-proxy SPA server so the React frontend and FastAPI API share a single origin (`/api/v1/*` and `/health/*` proxied to `backend:8000`):

```text
Client Browser (HTTPS via external TLS terminator in production)
   │
   ▼ :8080 (frontend: nginxinc/nginx-unprivileged:1.27-alpine)
   ├── /            ──► Static Vite SPA bundle + tight CSP & browser security headers
   └── /api/,/health/ ──► Reverse proxy ──► backend:8000 (uvicorn + Python 3.11-slim, non-root)
                                               ├── Read-only mount: /app/bundle (XGBoost + SHAP SHA-256 verified)
                                               ├── Optional outbound HTTPS ──► OpenAI / Gemini API (when enabled)
                                               └── postgres:5432 (postgres:16-alpine, migrated by `migrate` job)
```

---

## 2. Deployment Assets Added

| File | Purpose |
|---|---|
| [backend/Dockerfile](../../backend/Dockerfile) | Non-root (`uid 10001`) `python:3.11-slim` FastAPI container with `HEALTHCHECK` on `/health/live`; excludes datasets, models, and secrets. |
| [frontend/Dockerfile](../../frontend/Dockerfile) | Multi-stage `node:20-alpine` build + unprivileged `nginxinc/nginx-unprivileged:1.27-alpine` runtime on port `8080`. |
| [frontend/nginx.conf](../../frontend/nginx.conf) | SPA `try_files`, immutable asset caching, `/api/` and `/health/` upstream proxy, `server_tokens off`, and strict browser CSP (`connect-src 'self'`). |
| [docker-compose.yml](../../docker-compose.yml) | Orchestrates `postgres:16-alpine` (`pg_isready` healthcheck), one-shot `migrate` (`alembic upgrade head`), `backend` (read-only model bundle mount), and `frontend`. |
| [.env.compose.example](../../.env.compose.example) | Placeholder-only environment template (real `.env.compose` stays ignored by `.gitignore`). |
| [.dockerignore](../../.dockerignore), [backend/.dockerignore](../../backend/.dockerignore), [frontend/.dockerignore](../../frontend/.dockerignore) | Keep `.git/`, `.venv/`, `data/`, `artifacts/`, `node_modules/`, and `.env*` out of container build contexts. |
| [.github/workflows/ci.yml](../../.github/workflows/ci.yml) | Automated GitHub Actions CI running Ruff lint/format, MyPy, PostgreSQL 16 pytest suite, Vitest, and Vite production build on `main`. |

---

## 3. Environment & Secret Configuration Reference

All sensitive variables fail closed when invalid or missing in `staging`/`production`:

- **Database:** `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, composed into `postgresql+psycopg://...`. SQLite and missing `DATABASE_URL` are rejected when `APP_ENV=production`.
- **Auth & Sessions:** `JWT_SECRET_KEY` (>=32 non-placeholder characters), `COOKIE_SECURE` (`true` in HTTPS production; `false` only for non-TLS `staging` preview), `CORS_ALLOWED_ORIGINS` (explicit origin list; `*` disallowed in `production`).
- **ML Bundle:** `HOST_MODEL_BUNDLE_DIR` mounted read-only to `/app/bundle` with `REQUIRE_MODEL_SHA256_VERIFICATION=true`.
- **External AI Coach:** `LLM_PROVIDER` (`none` by default, or `openai` / `gemini` / `ollama`) and optional `LLM_API_KEY` + `LLM_MODEL`.

---

## 4. Operational Runbook

### 4.1 Model Bundle Preparation (Before Starting Stack)

```bash
python scripts/bootstrap_model_bundle.py --verify-only
```

For fresh machines with raw dataset present, omit `--verify-only` or supply a verified pre-built bundle matching SHA-256 `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`.

### 4.2 Initial Deployment & Database Migrations

```bash
cp .env.compose.example .env.compose
# Populate strong POSTGRES_PASSWORD and JWT_SECRET_KEY in .env.compose
docker compose --env-file .env.compose up -d --build
```

The `migrate` service runs `alembic upgrade head` automatically after `postgres` passes `pg_isready`, before `backend` starts.

### 4.3 Health Monitoring & Logs

- **Liveness:** `GET /health/live` (process uptime; does not depend on DB).
- **Readiness:** `GET /health/ready` (`200` only when configured DB connects + verified `XGBoost Primary C` bundle loads; `503` otherwise).
- **Logs:** Structured single-line JSON on stdout (`X-Request-ID`, status, latency_ms, redacted secrets/PII).

### 4.4 Database Backup, Restore & Rollback

- **Backup:** `docker compose exec postgres pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > backup_$(date +%Y%m%d).sql`
- **Restore:** `docker compose exec -T postgres psql -U "$POSTGRES_USER" "$POSTGRES_DB" < backup_YYYYMMDD.sql`
- **Schema Rollback:** `docker compose run --rm backend alembic downgrade -1` (verify against staging backup before production downgrade).
- **Application Rollback:** Redeploy previous pinned Git tag/image digest and verify `/health/ready`.

---

## 5. Offline Validation Performed

- `docker compose --env-file .env.compose.example config --quiet` -> exit code `0` (valid Compose v2 syntax & interpolation).
- YAML structural validation via PyYAML confirmed `.github/workflows/ci.yml` (`['backend', 'frontend']`) and `docker-compose.yml` (`['postgres', 'migrate', 'backend', 'frontend']`).
- **Limitation:** Live `docker compose build` / `docker compose up` image execution was **not run locally** because the Docker Desktop Linux engine pipe (`//./pipe/dockerDesktopLinuxEngine`) is not running on this workstation.
