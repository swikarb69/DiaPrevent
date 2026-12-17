# DiaPrevent Backend (Phase 5.2 Database Foundation)

Modular FastAPI application and SQLAlchemy 2.0 + Alembic database foundation for **DiaPrevent**, implemented under [system_architecture.md](../docs/architecture/system_architecture.md), [database_design.md](../docs/architecture/database_design.md), and [api_design.md](../docs/architecture/api_design.md).

> **Phase 5.2 Scope Notice:**
> This milestone adds environment-driven database configuration (`PostgreSQL` & dev `SQLite`), the `10` approved Core MVP SQLAlchemy ORM tables, initial Alembic migration `001_mvp_core`, and real `/health/ready` connectivity probing. **Authentication/JWT, user registration/password reset, ML inference (`XGBoost Primary C`), AI Health Coach endpoints, and the `5` secondary database tables (`medical_reports`, `extracted_report_values`, `health_measurements`, `activity_logs`, `lifestyle_logs`) are not implemented yet.**

---

## Directory Structure

```text
backend/
├── alembic/
│   ├── versions/
│   │   └── 001_mvp_core_mvp_core.py  # Initial migration for the 10 MVP tables
│   ├── env.py                        # Resolves URL from DATABASE_URL / Alembic config
│   └── script.py.mako
├── app/
│   ├── __init__.py
│   ├── main.py                       # FastAPI factory, lifespan DB setup/dispose, CORS, error handlers
│   ├── api/
│   │   ├── __init__.py
│   │   ├── router.py                 # Versioned API v1 router registration
│   │   └── routes/
│   │       ├── __init__.py
│   │       └── health.py             # /health/live and /health/ready endpoints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py                 # Pydantic Settings + masked DATABASE_URL validation
│   │   ├── exceptions.py             # Standardized JSON error envelope handlers
│   │   └── logging.py                # Structured JSON logging with secret/URL/PII redaction
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py                   # SQLAlchemy 2.0 Base + deterministic naming conventions + JSONVariant
│   │   ├── session.py                # Engine creation, SQLite FK pragma, DatabaseManager, get_db dependency
│   │   └── models/
│   │       ├── __init__.py           # Exports MVP_TABLE_NAMES (10 tables)
│   │       ├── assessment.py         # assessments, assessment_results
│   │       ├── audit.py              # audit_events
│   │       ├── auth.py               # users, auth_sessions, password_reset_tokens, user_profiles, user_consents
│   │       └── coach.py              # coach_conversations, coach_messages
│   └── schemas/
│       ├── __init__.py
│       ├── errors.py                 # ErrorDetail / ErrorResponse schemas
│       └── health.py                 # LivenessResponse / ReadinessResponse schemas
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_config.py
│   ├── test_db_foundation.py
│   ├── test_health.py
│   ├── test_migrations.py
│   └── test_models.py
├── .env.example                      # Placeholder environment variables (never commit real .env)
├── .gitignore                        # Allows tracking .env.example while keeping .env ignored
├── alembic.ini
├── README.md
└── requirements.txt
```

---

## Environment Setup & Database Configuration

Using the project Python `3.11.15` virtual environment from repository root (`D:\00. GITHUB\DiaPrevent`):

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m pip check
Copy-Item backend\.env.example backend\.env
```

Database environment variables in [`backend/.env.example`](.env.example):

- `DATABASE_URL` — Optional in Phase 5.2 (`None` when blank). Supports PostgreSQL (`postgresql+psycopg://USER:CHANGE_ME@localhost:5432/diaprevent`) and local dev SQLite (`sqlite:///./diaprevent_dev.db`). Bare `postgresql://` URLs automatically normalize to `postgresql+psycopg://`; SQLite is disallowed when `APP_ENV=production`.
- `DB_POOL_SIZE` (default `5`), `DB_MAX_OVERFLOW` (default `10`), `DB_POOL_TIMEOUT` (default `30`), `DB_ECHO` (default `false`; disallowed in `production`).

Never commit `backend/.env` or real database credentials.

---

## Running Alembic Migrations

From `D:\00. GITHUB\DiaPrevent\backend` (with `DATABASE_URL` configured in `.env` or environment):

```powershell
# Apply initial MVP schema (001_mvp_core -> 10 tables)
..\.venv\Scripts\python.exe -m alembic upgrade head

# Roll back initial migration cleanly
..\.venv\Scripts\python.exe -m alembic downgrade base
```

---

## Available Health Endpoints

Both root probes (`/health/live`, `/health/ready`) and versioned mounts (`${API_V1_PREFIX}/health/live`, `${API_V1_PREFIX}/health/ready`) are active:

- `GET /health/live` — Process liveness (`200 OK`, independent of database connectivity).
- `GET /health/ready` — Dependency readiness probe:
  - `DATABASE_URL` unset -> `200 OK` (`database: "not_configured"`, `ml_inference: "not_configured"`).
  - `DATABASE_URL` configured & `SELECT 1` succeeds -> `200 OK` (`database: "available"`, `ml_inference: "not_configured"`).
  - `DATABASE_URL` configured & unreachable -> `503 Service Unavailable` (`status: "unavailable"`, `database: "unavailable"` without leaking credentials/URLs).

---

## Running Tests

```powershell
# Backend tests only (run inside backend/)
cd backend
..\.venv\Scripts\python.exe -m pytest tests -v

# Optional live disposable PostgreSQL migration test
$env:DIAPREVENT_TEST_POSTGRES_URL="postgresql+psycopg://postgres:CHANGE_ME@localhost:5432/diaprevent_test"
..\.venv\Scripts\python.exe -m pytest tests -m postgresql -v

# Full repository suite from repository root (research + backend)
.\.venv\Scripts\python.exe -m pytest -v
```
