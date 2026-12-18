# DiaPrevent Phase 5.10 — Stage 5.10.2: Live PostgreSQL 16 Validation Report

**Date:** 2026-12-19  
**Repository:** `D:\00. GITHUB\DiaPrevent` (`main`)  
**PostgreSQL Engine Under Test:** `postgres:16-alpine` (`PostgreSQL 16.16 on x86_64-pc-linux-musl`, compiled by `gcc 15.2.0`) running in isolated disposable container `diaprevent-pg16-test` / `diaprevent-pg16-retest` on `127.0.0.1:15432` (never touching personal/production databases or SQLite).

---

## 1. Migration, Schema, Type & Integrity Verification

Executed cleanly via `DIAPREVENT_TEST_POSTGRES_URL` pointing exclusively to disposable `postgresql+psycopg://...`:

- **Alembic Lifecycle (`test_postgresql_disposable_migration_lifecycle`):** Verified clean `upgrade head` (`001_mvp_core`), `downgrade base`, and re-`upgrade head` against live PostgreSQL 16.16.
- **10 MVP Tables Confirmed (`MVP_TABLE_NAMES`):** `users`, `user_profiles`, `user_consents`, `auth_sessions`, `password_reset_tokens`, `assessments`, `assessment_results`, `coach_conversations`, `coach_messages`, `audit_events`.
- **PostgreSQL-Native Types & Constraints Inspected:**
  - `assessments.inputs_json` mapped to native PostgreSQL `JSONB`; `assessments.id` mapped to native `UUID`.
  - Foreign-key reference `assessments -> users` (`inspector.get_foreign_keys("assessments")`) and index presence (`inspector.get_indexes("assessments")`) verified live.
  - Case-insensitive unique email index enforced (`409 EMAIL_EXISTS` on duplicate `pguser@example.edu`).
  - Transaction `IntegrityError` and clean `session.rollback()` verified on duplicate-email SQL `INSERT`.

---

## 2. Live PostgreSQL 16 Functional & Concurrency Workflows

Executed via `pytest -m postgresql -v` (`test_postgresql_16_full_mvp_workflows_types_and_concurrency`):

1. **Readiness Probe:** `GET /health/ready` returned `200` (`integrations.database = "available"`).
2. **Registration & Login:** `POST /api/v1/auth/register` (`201`) and `POST /api/v1/auth/login` (`200`) with Argon2id verification and `HttpOnly` refresh cookie issuance.
3. **Concurrent Refresh Race Under MVCC:** `ThreadPoolExecutor(max_workers=2)` competing on the same refresh token returned `[200, 401]` (single winner + fail-closed reuse rejection).
4. **ML Assessment Persistence & Retrieval:** `POST /api/v1/assessments` (`201`) persisted `assessments` + `assessment_results` (`XGBoost Primary C`, SHAP enabled); `GET /api/v1/assessments/{id}` returned `200` with persisted record.
5. **Coach Conversation & Emergency Persistence:** `POST /api/v1/coach/conversations` (`201`) + `POST .../messages` emergency red-flag test (`200`, `emergency_triggered = true`, `JSONB` citations persisted).
6. **Owner-Scoped Isolation:** Second synthetic PostgreSQL user (`other-pg@example.edu`) received `404` when querying the first user's assessment and coach conversation.
7. **Account Deletion Cascade & Anonymized Audit:** `DELETE /api/v1/privacy/account` returned `204` for both synthetic accounts, leaving `users` empty while preserving `2` anonymized `account_deleted` `audit_events` (`user_id = None`).

---

## 3. Disposable Volume Persistence & Database Outage Recovery

Tested live against container `diaprevent-pg16-test` backed by named disposable volume `diaprevent_pg16_test_data`:

1. Migrated schema (`001_mvp_core`) and registered synthetic user `persist-pg@example.edu` (`201`), verifying `/health/ready` -> `200 available` (`BEFORE_STOP: 200 available 201`).
2. Stopped PostgreSQL container (`docker stop diaprevent-pg16-test`): `/health/ready` failed closed with **`503 unavailable`** and logged sanitized `Database readiness check failed` without credentials (`WHILE_STOPPED: 503 unavailable`).
3. Restarted PostgreSQL container (`docker start diaprevent-pg16-test`) and waited for `pg_isready`: `/health/ready` recovered to **`200 available`** and `POST /api/v1/auth/login` with `persist-pg@example.edu` succeeded **`200`** (`AFTER_RESTART: 200 available LOGIN: 200`), proving volume persistence across DB restart.
4. Disposable test container and volume (`diaprevent-pg16-test`, `diaprevent_pg16_test_data`) cleanly removed afterwards.

---

## 4. Test Execution Summary

- `pytest -m postgresql -v` (re-run after final edit to [test_postgresql_workflows.py](../../backend/tests/test_postgresql_workflows.py)): **2 passed, 163 deselected, 3 warnings in 9.75s**.
- `ruff check backend/tests/test_postgresql_workflows.py` & `ruff format --check`: **All checks passed**.
