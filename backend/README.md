# DiaPrevent Backend (Phase 5.1 Foundation)

Modular FastAPI application foundation for **DiaPrevent**, established strictly under [system_architecture.md](../docs/architecture/system_architecture.md) and [api_design.md](../docs/architecture/api_design.md).

> **Phase 5.1 Scope Notice:**  
> This milestone establishes configuration, structured logging, centralized error handling, CORS, and process health endpoints only. **Database integration (PostgreSQL/SQLAlchemy/Alembic), authentication/JWT, ML model inference (`XGBoost Primary C`), and AI Health Coach endpoints are not implemented yet.**

---

## Directory Structure

```text
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app factory, lifespan, CORS, request ID middleware
│   ├── api/
│   │   ├── __init__.py
│   │   ├── router.py        # Versioned API v1 router registration
│   │   └── routes/
│   │       ├── __init__.py
│   │       └── health.py    # /health/live and /health/ready endpoints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py        # Pydantic Settings environment configuration
│   │   ├── exceptions.py    # Centralized error handlers & standard JSON error envelope
│   │   └── logging.py       # Structured JSON logging with secret/PII redaction
│   └── schemas/
│       ├── __init__.py
│       ├── errors.py        # ErrorDetail / ErrorResponse schemas
│       └── health.py        # LivenessResponse / ReadinessResponse schemas
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_config.py
│   └── test_health.py
├── .env.example             # Placeholder environment variables (no secrets)
├── .gitignore               # Allows tracking .env.example while keeping .env ignored
├── README.md
└── requirements.txt
```

---

## Environment Setup & Installation

Using the existing project Python `3.11.15` virtual environment from the repository root (`D:\00. GITHUB\DiaPrevent`):

```powershell
# Windows PowerShell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

To configure local environment variables:

```powershell
Copy-Item backend\.env.example backend\.env
```

Never commit `backend/.env` or real secrets. All environment variables are documented in [`.env.example`](.env.example):

- `APP_NAME` (default: `DiaPrevent API`)
- `APP_ENV` (`development` | `test` | `staging` | `production`, default: `development`)
- `APP_VERSION` (default: `0.1.0`)
- `API_V1_PREFIX` (default: `/api/v1`)
- `DEBUG` (default: `false`; rejected if `true` in `production`)
- `HOST` (default: `127.0.0.1`)
- `PORT` (`1..65535`, default: `8000`)
- `LOG_LEVEL` (`DEBUG` | `INFO` | `WARNING` | `ERROR` | `CRITICAL`, default: `INFO`)
- `CORS_ALLOWED_ORIGINS` (JSON list or comma-separated `http://`/`https://` origins; `"*"` disallowed in `production`)

---

## Running the Development Server

From `D:\00. GITHUB\DiaPrevent\backend`:

```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI docs (non-production): `http://127.0.0.1:8000/docs`

---

## Available Health Endpoints

Both root probes (`/health/live`, `/health/ready`) and versioned mounts (`${API_V1_PREFIX}/health/live`, `${API_V1_PREFIX}/health/ready`) are active:

- `GET /health/live` — Process liveness check returning `{"status": "alive", ...}`.
- `GET /health/ready` — Initialization check returning `{"status": "initialized", "app_initialized": true, "integrations": {"database": "not_configured", "ml_inference": "not_configured"}}`. In Phase 5.1, neither database nor ML inference is integrated, so both explicitly report `"not_configured"`.

---

## Running Automated Tests

Run the backend tests cleanly:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -v
```

Or run the entire repository suite (research tests + backend tests) from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
