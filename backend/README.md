# DiaPrevent Backend (Phase 5.4 User Foundation & Eligibility)

Modular FastAPI application with SQLAlchemy 2.0 + Alembic database foundation, Argon2id/JWT authentication, profile/consent lifecycle, and server-side cohort eligibility gating for **DiaPrevent**, implemented under [system_architecture.md](../docs/architecture/system_architecture.md), [database_design.md](../docs/architecture/database_design.md), [api_design.md](../docs/architecture/api_design.md), and [security_privacy_and_medical_safety.md](../docs/architecture/security_privacy_and_medical_safety.md).

> **Phase 5.4 Scope Notice:**
> Implements user profile endpoints, append-only versioned consent management, JSON privacy export, password-reauthenticated account deletion, and server-side research ML / AI Coach eligibility gating (`get_eligible_assessment_user`, `get_coach_authorized_user`). ML assessments (`XGBoost Primary C`), AI Health Coach endpoints, production SMTP delivery, and the `5` secondary database tables (`medical_reports`, `extracted_report_values`, `health_measurements`, `activity_logs`, `lifestyle_logs`) follow in later phases.

---

## Directory Structure

```text
backend/
├── alembic/
│   ├── versions/
│   │   └── 001_mvp_core_mvp_core.py       # Initial migration for the 10 MVP tables
│   ├── env.py
│   └── script.py.mako
├── app/
│   ├── __init__.py
│   ├── main.py                            # FastAPI factory, lifespan DB/rate-limiter/email-sink setup
│   ├── api/
│   │   ├── __init__.py
│   │   ├── router.py                      # Versioned API v1 router (/health, /auth, /profile, /privacy)
│   │   ├── dependencies/
│   │   │   ├── __init__.py
│   │   │   └── auth.py                    # Bearer JWT, ML eligibility, and AI Coach consent dependencies
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── auth.py                    # /api/v1/auth/* endpoints
│   │       ├── health.py                  # /health/live and /health/ready endpoints
│   │       ├── privacy.py                 # /api/v1/privacy/* consent, export & deletion endpoints
│   │       └── profile.py                 # /api/v1/profile GET/PATCH endpoints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py                      # Pydantic Settings (DB, JWT, cookie, rate-limit settings)
│   │   ├── exceptions.py                  # Standardized JSON error envelope handlers
│   │   ├── logging.py                     # Structured JSON logging with secret/URL/PII redaction
│   │   ├── rate_limit.py                  # Single-process sliding-window rate limiter
│   │   └── security.py                    # Argon2id hashing, HS256 JWTs, 256-bit tokens, SHA-256
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── session.py
│   │   └── models/
│   │       ├── __init__.py
│   │       ├── assessment.py
│   │       ├── audit.py
│   │       ├── auth.py
│   │       └── coach.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── auth.py                        # Registration, login, consent, and reset schemas
│   │   ├── errors.py
│   │   ├── health.py
│   │   ├── privacy.py                     # Consent ledger, export, and account deletion schemas
│   │   └── profile.py                     # Profile and eligibility schemas
│   └── services/
│       ├── __init__.py
│       ├── audit_service.py               # Sanitized audit_events persistence
│       ├── auth_service.py                # Registration, login, pathway resolution
│       ├── consent_service.py             # Append-only versioned consent tracking
│       ├── eligibility_service.py         # Server-side cohort + consent gating
│       ├── password_reset_service.py      # Reset tokens + DevEmailSink / DeferredProductionEmailSink
│       ├── profile_service.py             # Profile management, JSON export, account deletion
│       └── token_service.py               # Refresh rotation, reuse detection, logout
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_auth_api.py
│   ├── test_config.py
│   ├── test_db_foundation.py
│   ├── test_eligibility.py
│   ├── test_health.py
│   ├── test_migrations.py
│   ├── test_models.py
│   ├── test_password_reset.py
│   ├── test_profile_and_consent.py
│   └── test_security.py
├── .env.example
├── .gitignore
├── alembic.ini
├── README.md
└── requirements.txt
```

---

## Authentication Endpoints (`/api/v1/auth`)

- `POST /api/v1/auth/register` (`201 Created`): Validates email, `12..128` char Argon2id password, adult attestation, `diabetes_care_status`, and explicit `privacy_policy` acceptance (never auto-granting research or AI Coach consent). Issues access JWT + `HttpOnly` refresh cookie.
- `POST /api/v1/auth/login` (`200 OK`): Verifies credentials against Argon2id with constant-work dummy hashing for unknown emails; returns generic `401 INVALID_CREDENTIALS` on failures.
- `POST /api/v1/auth/refresh` (`200 OK`): Rotates `HttpOnly` refresh cookie atomically; revokes the entire `token_family_id` immediately if token reuse or a concurrent refresh race is detected.
- `POST /api/v1/auth/logout` (`204 No Content`): Idempotently revokes the refresh session and clears the refresh cookie.
- `POST /api/v1/auth/password-reset/request` (`202 Accepted`): Issues a `256`-bit random single-use `15`-min token stored solely as a SHA-256 hash; returns identical `202` regardless of account existence (`DevEmailSink` in dev/test; deferred SMTP placeholder in staging/production).
- `POST /api/v1/auth/password-reset/confirm` (`200 OK`): Enforces password policy (`12..128` chars), atomically consumes the reset token, updates the Argon2id hash, and revokes all active user refresh sessions.

---

## Profile, Consents, Eligibility & Privacy (`/api/v1/profile`, `/api/v1/privacy`)

- `GET /api/v1/profile` (`200 OK`): Returns profile preferences, resolved pathway (`adult_assessment`, `pediatric_blocked`, `status_clarification_educational`, `prediabetes_support`, `diagnosed_support`), latest consent states, and server-side eligibility.
- `PATCH /api/v1/profile` (`200 OK`): Partially updates `display_name`, `preferred_units`, `diabetes_care_status`, `age_bracket_default`, and `sex_default` while prohibiting client-side `is_adult` escalation.
- `GET /api/v1/privacy/consents` / `POST /api/v1/privacy/consents` (`200` / `201`): Inspects or appends immutable consent acceptance/revocation entries (`privacy_policy`, `research_ml_disclaimer`, `ai_coach_disclaimer`).
- `GET /api/v1/privacy/export` (`200 OK`): Downloads a JSON export of user account, profile, consents, assessments, and coach conversations without password hashes or token secrets.
- `DELETE /api/v1/privacy/account` (`204 No Content`): Re-authenticates the user's password (`401 INVALID_PASSWORD` on mismatch), cascades deletion across user records, and retains anonymized `audit_events`.

---

## Security & Rate-Limiting Notes

- **JWT Signing (`HS256`):** Requires an explicit `>= 32`-character `JWT_SECRET_KEY` in `staging` and `production`; in `development`/`test`, generates an ephemeral in-memory random key if unset (never hardcoded).
- **Rate Limiting:** `InMemoryRateLimiter` protects `/auth/login`, `/auth/password-reset/*`, `/auth/register`, and `/auth/refresh` inside a single API worker process. It is **not** a distributed multi-worker production rate limiter (a shared Redis store is needed before scaling multiple API workers).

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
