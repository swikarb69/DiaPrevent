# DiaPrevent — Phase 6.3 Production Database Provisioning Report

- **Document:** `reports/phase6_3_database_report.md`
- **Phase:** Phase 6.3 — Production Database Provisioning (Neon Free PostgreSQL)
- **Date:** 2026-12-20
- **Baseline Commit:** `c6be4e0a77a45148f77d0117696c6e884ba4f80a`
- **Phase Status:** **`COMPLETE`**

---

## 1. Provisioned Cloud Database & Verified Free-Tier Terms

| Property | Verified Value |
|---|---|
| **Provider & Tier** | **Neon Free Tier (`free_v3`)** — `$0 / ₹0 per month`, no credit card / billing enabled |
| **Organization ID** | `org-muddy-union-22940404` |
| **Project Name & ID** | `diaprevent-production` (`delicate-term-83448754`) |
| **Primary Branch & ID** | `production` (`br-curly-cake-bicw31b9`) |
| **AWS Region** | `aws-ap-southeast-1` (Singapore) |
| **Verified Engine Version** | `PostgreSQL 18.7` (`aarch64-unknown-linux-gnu`) |
| **Storage Allowance** | `1 GB` (`1,073,740,800` bytes) per project |
| **Compute & Autoscaling** | `0.25 CU` min to `2 CU` max (`100 CU-hours/mo` free allowance; `5 GB` egress/mo) |
| **Scale-to-Zero / Sleep** | Default `5 min` inactivity auto-suspend (`suspend_timeout_seconds: 0`); cold-wake ~`0.5–1.6s` |
| **Branches & PITR Window** | Up to `10` copy-on-write branches; `6 hours` (`21,600s`) history retention window |
| **Transport Encryption** | Strict TLS (`sslmode=require`, `channel_binding=require`) on both pooled & unpooled endpoints |

---

## 2. Work Completed (`neon-postgres` Skill & Application Wiring)

- **Neon Tooling & MCP Setup:**
  - Verified existing Antigravity Neon MCP server configuration (`https://mcp.neon.tech/mcp`, OAuth mode) in user MCP config (`C:\Users\swika\.gemini\config\mcp_config.json` & `settings.json`, preserved intact).
  - Installed missing `neon` and `neon-postgres` user-level agent skills (`up to date` in `neon skills status --global`).
  - Linked workspace to `delicate-term-83448754` (`branch: production`), initialized [`neon.ts`](../neon.ts), ran `neon deploy` (creating gitignored `.env.local` with `DATABASE_URL` pooled & `DATABASE_URL_UNPOOLED` direct), and added root `package.json` `build` / `test` wrapper scripts alongside `@neon/config` + `@neon/env`.
- **PostgreSQL Driver & Pooled vs. Direct Wiring (`neon-postgres` Best Practices):**
  - Preserved SQLAlchemy `2.0` + `psycopg[binary]` v3 + Alembic stack without altering the 10-table MVP schema (`001_mvp_core`).
  - Added `DATABASE_URL_UNPOOLED` support to [`backend/app/core/config.py`](../backend/app/core/config.py), [`backend/alembic/env.py`](../backend/alembic/env.py), [`backend/.env.example`](../backend/.env.example), and [`render.yaml`](../render.yaml) so web traffic uses pooled `DATABASE_URL` (`-pooler` PgBouncer) while `alembic upgrade head` uses direct `DATABASE_URL_UNPOOLED` when supplied.
  - Added `normalize_postgres_driver_url(...)` in [`backend/app/db/session.py`](../backend/app/db/session.py) so raw Neon `postgresql://` / `postgres://` URLs automatically normalize to `postgresql+psycopg://` across both FastAPI (`DatabaseManager`) and Alembic (`create_db_engine`) without falling back to `psycopg2`.
  - Updated [`backend/tests/test_postgresql_workflows.py`](../backend/tests/test_postgresql_workflows.py) and [`backend/tests/test_migrations.py`](../backend/tests/test_migrations.py) accordingly.

---

## 3. Database Migration, Lifecycle & Verification Results

### A. Non-Destructive Production Branch Verification (`production` / `br-curly-cake-bicw31b9`)
Executed via scratch verification script (`verify_neon_phase63.py`, zero secrets printed) directly against Neon `production`:
1. Verified pooled `DATABASE_URL` (`-pooler`) and direct `DATABASE_URL_UNPOOLED` both carry `channel_binding=require&sslmode=require`.
2. Confirmed database began empty (`Tables before migration: []`) on `PostgreSQL 18.7`.
3. Executed `alembic upgrade head` (`001_mvp_core`) via `DATABASE_URL_UNPOOLED` -> created all `10` MVP tables (`users`, `user_profiles`, `auth_sessions`, `password_reset_tokens`, `user_consents`, `assessments`, `assessment_results`, `coach_conversations`, `coach_messages`, `audit_events`) plus `alembic_version`.
4. Executed full FastAPI startup (`create_app`) against pooled `DATABASE_URL` + verified `artifacts/bundle`:
   - `GET /health/live` -> `200`, `GET /health/ready` -> `200` (`{'database': 'available', 'ml_inference': 'available'}`).
   - `POST /api/v1/auth/register` -> `201`, `POST /api/v1/auth/login` -> `200`.
   - `POST /api/v1/assessments` (21 features + SHAP) -> `201` (`below_research_operating_points`).
   - `POST /api/v1/auth/logout` -> `204` followed by `POST /api/v1/auth/refresh` (with `Secure` HTTPS cookie) -> `401`.
   - Simulated full application restart (`app2 = create_app(...)`, fresh engine): `login` (`200`), `refresh` (`200`), and `GET /api/v1/assessments` (`200`, persisted count `1`).
   - `DELETE /api/v1/privacy/account` -> `204`; post-deletion login -> `401`; confirmed **`0` leftover synthetic users** remain on Neon `production`.

### B. Ephemeral Copy-on-Write Branch Full Suite (`verify-phase63` / `br-empty-surf-biv42ge4`)
Executed against a temporary Neon branch cloned from `production` (and deleted immediately afterward so `production` data/tables were never downgraded or dropped):
- `.\.venv\Scripts\python.exe -m pytest backend/tests -v` *(with `DIAPREVENT_TEST_POSTGRES_URL`)* → **`120 passed, 1 skipped` in `65.43s`**
  - `test_postgresql_disposable_migration_lifecycle`: **PASSED**
  - `test_postgresql_16_full_mvp_workflows_types_and_concurrency` (`UUID`, `JSONB`, FKs, unique email index, concurrent refresh lock, rollback, deletion cascade): **PASSED**
  - `test_live_external_llm_provider_e2e`: **SKIPPED** *(Phase 6.4 Gemini API key pending)*
- `npm run build` → **PASSED** (`tsc -b && vite build`, `2.97s`, `dist/assets/index-BvKuMxFi.js`)
- `ruff check`, `ruff format --check`, `mypy backend/app` → **PASSED** (`0` issues across `50` backend files)

---

## 4. Neon Free Backup, Export & Recovery Runbook

Because Neon Free includes a **`6-hour` instant restore / PITR history window** (`history_retention_seconds: 21600`) rather than multi-week automated snapshots, use direct non-pooled connections for safe schema/logical backups:

1. **Pre-Migration Safety Branch (Recommended before any future `alembic upgrade`):**
   ```powershell
   neon branches create --name pre-migration-backup --parent production --project-id delicate-term-83448754 --org-id org-muddy-union-22940404 --no-secrets
   ```
2. **Encrypted Logical Export (`pg_dump` via Direct Connection, never committed to Git):**
   ```powershell
   neon env pull --env-file .env.backup
   # Run pg_dump in your local shell against $env:DATABASE_URL_UNPOOLED into an encrypted local backup folder (outside repo)
   pg_dump "$env:DATABASE_URL_UNPOOLED" --format=custom --no-owner --no-privileges --file=diaprevent_backup.dump
   ```
3. **Recovery / Restore:**
   - **Within `6 hours`:** Restore `production` cleanly via Neon Instant Restore / PITR (`neon branches restore production ...`) after creating a diagnostic branch first.
   - **Beyond `6 hours`:** Create a clean target branch/database and restore via `pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL_UNPOOLED" diaprevent_backup.dump`, then verify `alembic current` and `/health/ready`.

---

## 5. Security & Free-Tier Limitations Summary

- Zero database URLs, credentials, or `.env.local` contents were printed or committed (`DATABASE_URL` remains gitignored in `.env.local`).
- Known Free-Tier operational constraints: `5-minute` idle compute scale-to-zero (`~1.0–1.6s` observed cold-wake latency on `/health/ready`), `1 GB` project storage limit, `100 CU-hours/mo` cap, and `6-hour` PITR history window.
- `LLM_PROVIDER=gemini` and `EMAIL_PROVIDER=smtp` remain ready for live verification in **Phase 6.4** once user credentials are supplied.
