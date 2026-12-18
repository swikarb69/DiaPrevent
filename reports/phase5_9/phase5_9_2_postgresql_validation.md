# DiaPrevent — Phase 5.9.2: Live PostgreSQL 16 Validation Report

**Date:** 2026-12-19  
**Stage Status:** **BLOCKED / NOT VERIFIED** (Live PostgreSQL 16 execution skipped; offline DDL & integration harness verified)

---

## 1. Environment & Blocker Inspection

- **Docker Client (`docker.exe`):** Version `29.9.3` installed at `C:\Users\swika\AppData\Local\Programs\DockerDesktop\resources\bin\docker.exe`.
- **Docker Engine Check (`docker ps`):** Failed — `open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.`
- **Windows Services (`Get-Service *docker*, *postgres*`):** No active Docker Engine or PostgreSQL service running on this host.
- **`DIAPREVENT_TEST_POSTGRES_URL`:** Unset.

Per Phase 5.9 rules, SQLite was **never** substituted as PostgreSQL verification.

---

## 2. Offline & Automated Suite Coverage Implemented

Added [`backend/tests/test_postgresql_workflows.py`](../../backend/tests/test_postgresql_workflows.py) (`@pytest.mark.postgresql`) covering all required live PostgreSQL 16 checks alongside [`backend/tests/test_migrations.py`](../../backend/tests/test_migrations.py):

1. Clean schema reset & Alembic `upgrade head` (`001_mvp_core`) on isolated disposable DB.
2. Verification of all `10` MVP tables and PostgreSQL-native `JSONB` (`inputs_json`, `citations_json`), `UUID`, `TIMESTAMPTZ`, and `uq_users_email_lower` functional lowercase index.
3. Live `/health/ready` (`database: available`), registration, case-insensitive duplicate email conflict (`409 EMAIL_EXISTS`), login, atomic two-thread concurrent refresh race against PostgreSQL MVCC, assessment + SHAP persistence, AI Coach persistence, rollback on `IntegrityError`, and cascading `DELETE /api/v1/privacy/account` retaining anonymized `audit_events` (`user_id IS NULL`).

### Executed Test Summary
- `.\.venv\Scripts\python.exe -m pytest backend/tests/test_migrations.py backend/tests/test_models.py backend/tests/test_postgresql_workflows.py -v`: **`8 passed, 2 skipped`** (offline PostgreSQL DDL, SQL generation, and SQLite structural tests passed; the `2` live `@pytest.mark.postgresql` tests skipped because `DIAPREVENT_TEST_POSTGRES_URL` is unset).
- `.\.venv\Scripts\python.exe -m pytest -m postgresql -v`: **`2 skipped, 157 deselected`**.

---

## 3. Exact User Commands to Execute Live PostgreSQL 16 Validation

Start Docker Desktop manually, then run an isolated disposable PostgreSQL 16 container and remove it afterward:

```powershell
# 1. Start an isolated, ephemeral PostgreSQL 16 instance (random/disposable test credentials)
docker run -d --name diaprevent-pg16-test `
  -e POSTGRES_USER=diaprevent_test `
  -e POSTGRES_PASSWORD=DisposableTestPass_2026 `
  -e POSTGRES_DB=diaprevent_test `
  -p 55432:5432 postgres:16-alpine

# 2. Wait briefly for readiness, then execute live PostgreSQL Alembic + integration tests
$env:DIAPREVENT_TEST_POSTGRES_URL="postgresql+psycopg://diaprevent_test:DisposableTestPass_2026@127.0.0.1:55432/diaprevent_test"
.\.venv\Scripts\python.exe -m pytest -m postgresql -v

# 3. Clean up strictly the disposable test container and clear env var
Remove-Item Env:DIAPREVENT_TEST_POSTGRES_URL
docker rm -f diaprevent-pg16-test
```
