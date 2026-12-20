# DiaPrevent Phase 5.10 — Stage 5.10.4: Complete Docker Compose Deployment Rehearsal

**Date:** 2026-12-20  
**Repository:** `D:\00. GITHUB\DiaPrevent` (`main`)  
**Compose Project:** `diaprevent-rehearsal` (`docker-compose.yml` + out-of-tree rehearsal env file, `FRONTEND_PORT=18080`, `APP_ENV=staging`, `COOKIE_SECURE=true`, `LLM_PROVIDER=none`)

---

## 1. Real Configuration Issues Caught & Fixed During Rehearsal

1. **Missing `tsconfig.node.json` in [frontend/Dockerfile](../../frontend/Dockerfile):**
   - Multi-stage `COPY index.html tsconfig.json tsconfig.app.json tsconfig.node.json ...` failed during image build because `tsconfig.node.json` does not exist in `frontend/`. Removed the nonexistent file reference; image rebuilt cleanly (`74MB`).
2. **`COOKIE_SECURE=false` under `APP_ENV=staging` in [.env.compose.example](../../.env.compose.example):**
   - When `backend` first started inside Compose, `Settings` failed closed with `Value error, COOKIE_SECURE cannot be disabled in staging/production`, proving fail-closed startup enforcement while uncovering an inaccurate comment in `.env.compose.example`. Updated [.env.compose.example](../../.env.compose.example) to set `COOKIE_SECURE=true` as the baseline and document `APP_ENV=development` only for non-TLS HTTP testing on non-localhost IPs.
3. **Host Port `8080` Parameterization in [docker-compose.yml](../../docker-compose.yml):**
   - Host port `[::]:8080` was bound by local Oracle `TNSLSNR`; parameterized `127.0.0.1:${FRONTEND_PORT:-8080}:8080` so default `8080` remains unchanged while allowing clean isolated port overrides (`18080`).
4. **Nginx `add_header` Inheritance Drop in [frontend/nginx.conf](../../frontend/nginx.conf):**
   - Live HTTP inspection on `GET /` showed `Content-Security-Policy` missing because `location / { add_header Cache-Control "no-cache"; }` silently cancels top-level `server { add_header ... }` directives in nginx. Extracted [frontend/nginx-security-headers.conf](../../frontend/nginx-security-headers.conf) and included it explicitly in `server`, `location /assets/`, and `location /`. Re-verified `Content-Security-Policy` and `Cache-Control: no-cache` on both `/` and `/dashboard`.

---

## 2. Container Images, Permissions & Runtime Inspection

| Image / Container | UID / User | Size | Healthcheck / Status | Notes |
|---|---|---|---|---|
| `diaprevent-rehearsal-postgres-1` (`postgres:16-alpine`) | `postgres` | `435MB` | `Up (healthy)` (`pg_isready`) | Named persistent volume `diaprevent-rehearsal_diaprevent_pgdata` |
| `diaprevent-rehearsal-migrate-1` | `10001 (diaprevent)` | `2.38GB` | `Exited (0)` | Executed `alembic upgrade head` (`001_mvp_core`) before `backend` boot |
| `diaprevent-rehearsal-backend-1` | `10001 (diaprevent)` | `2.38GB` | `Up (healthy)` (`GET /health/live`) | Read-only `/app/bundle` mount, `uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| `diaprevent-rehearsal-frontend-1` | `101 (nginx)` | `74MB` | `Up (healthy)` (`GET /health/live` proxy) | Unprivileged `nginxinc/nginx-unprivileged:1.27-alpine`, `server_tokens off` |

> **Image Size Observation (Informational):** `backend` (`2.38GB`) reflects upstream `xgboost` CUDA wheel dependencies (`nvidia_nccl_cu12`) plus dev tools in `backend/requirements.txt`; splitting runtime vs dev requirements is recommended post-MVP.

---

## 3. Live Stack Functional, Persistence & Failure-Recovery Results

Verified end-to-end through `http://127.0.0.1:18080` (nginx reverse proxy -> FastAPI -> PostgreSQL 16 + XGBoost bundle):

- **Reverse Proxy & SPA Routing:** `GET /` (`200`), `GET /dashboard` (`200`), `GET /health/live` (`200`), `GET /health/ready` (`200`, `{"database": "available", "ml_inference": "available"}`).
- **Nginx Security Headers Confirmed:** `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'` and `Cache-Control: no-cache` on `/` and `/dashboard`.
- **Auth & 21-Item ML + SHAP Persistence:** Synthetic user registered (`201`), completed 21-item survey (`201`, `config_id = xgb_d5_lr0.05_unweighted`, `result_tier = below_research_operating_points`, `5` positive + `5` negative SHAP factors, zero `predicted_probability` in JSON).
- **Coach Guardrails:** Emergency symptom (`chest pain`) returned `200` (`emergency_triggered = true`); normal query under `LLM_PROVIDER=none` returned `503 LLM_UNAVAILABLE`.
- **Controlled Restart Persistence:** `docker compose restart backend frontend` -> `POST /api/v1/auth/login` (`200`) and `GET /api/v1/assessments/{id}` (`200`) succeeded using persisted PostgreSQL volume data.
- **Controlled Database Interruption & Recovery:** `docker compose stop postgres` -> `GET /health/live` stayed `200`, `GET /health/ready` failed closed with **`503 unavailable`**; after `docker compose start postgres`, `/health/ready` recovered cleanly to `200 available` and saved assessment remained readable (`200`).
- **Log Hygiene Scan:** Inspected full `docker compose logs backend --no-color`; zero passwords, bearer JWTs, PostgreSQL passwords, signing keys, or raw `inputs_json` medical survey keys appeared.
