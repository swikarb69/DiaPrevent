# DiaPrevent Backend (Phase 5.6 Safe AI Health Coach)

Modular FastAPI application with SQLAlchemy 2.0 + Alembic database foundation, Argon2id/JWT authentication, profile/consent lifecycle, server-side cohort eligibility gating, SHA-256-verified **XGBoost Primary C** assessment & SHAP explainability, and retrieval-augmented **AI Health Coach** with pre/post medical safety guardrails for **DiaPrevent**, implemented under [system_architecture.md](../docs/architecture/system_architecture.md), [database_design.md](../docs/architecture/database_design.md), [api_design.md](../docs/architecture/api_design.md), [security_privacy_and_medical_safety.md](../docs/architecture/security_privacy_and_medical_safety.md), and [ml_integration_design.md](../docs/architecture/ml_integration_design.md).

> **Phase 5.6 Scope Notice:**
> Implements all Core MVP backend capabilities (`/health`, `/auth`, `/profile`, `/privacy`, `/assessments`, `/dashboard`, `/coach`). Production SMTP delivery and the `5` secondary database tables (`medical_reports`, `extracted_report_values`, `health_measurements`, `activity_logs`, `lifestyle_logs`) remain intentionally deferred outside Core First MVP scope.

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
│   │   ├── router.py                      # Versioned API v1 router (/health, /auth, /profile, /privacy, /assessments, /dashboard, /coach)
│   │   ├── dependencies/
│   │   │   ├── __init__.py
│   │   │   └── auth.py                    # Bearer JWT, ML eligibility, and AI Coach consent dependencies
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── assessments.py             # /api/v1/assessments/* schema, submit, list, detail endpoints
│   │       ├── auth.py                    # /api/v1/auth/* endpoints
│   │       ├── coach.py                   # /api/v1/coach/conversations/* endpoints
│   │       ├── dashboard.py               # /api/v1/dashboard/summary endpoint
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
│   │   ├── assessments.py                 # 21-feature schema, validation, qualified result & dashboard schemas
│   │   ├── auth.py                        # Registration, login, consent, and reset schemas
│   │   ├── coach.py                       # Conversation, message, and citation schemas
│   │   ├── errors.py
│   │   ├── health.py
│   │   ├── privacy.py                     # Consent ledger, export, and account deletion schemas
│   │   └── profile.py                     # Profile and eligibility schemas
│   └── services/
│       ├── __init__.py
│       ├── assessment_service.py          # Assessment persistence, history, ownership, dashboard summary
│       ├── audit_service.py               # Sanitized audit_events persistence
│       ├── auth_service.py                # Registration, login, pathway resolution
│       ├── coach_safety.py                # Pre-LLM red-flag detector, post-LLM verifier, PII minimization
│       ├── coach_service.py               # AI Health Coach orchestration & persistence
│       ├── consent_service.py             # Append-only versioned consent tracking
│       ├── eligibility_service.py         # Server-side cohort + consent gating
│       ├── llm_client.py                  # Configurable OpenAI/Gemini/Ollama abstraction (fail-closed)
│       ├── ml_service.py                  # SHA-256 verified XGBoost Primary C + interventional SHAP
│       ├── password_reset_service.py      # Reset tokens + DevEmailSink / DeferredProductionEmailSink
│       ├── profile_service.py             # Profile management, JSON export, account deletion
│       ├── rag_service.py                 # Static CDC/NIDDK/ADA/WHO corpus & deterministic retriever
│       └── token_service.py               # Refresh rotation, reuse detection, logout
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_assessments_api.py
│   ├── test_auth_api.py
│   ├── test_coach_api.py
│   ├── test_coach_safety.py
│   ├── test_config.py
│   ├── test_db_foundation.py
│   ├── test_eligibility.py
│   ├── test_health.py
│   ├── test_migrations.py
│   ├── test_ml_service.py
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

## Research ML Assessments & Dashboard (`/api/v1/assessments`, `/api/v1/dashboard`)

- **Model Bundle Bootstrap:** Run `..\.venv\Scripts\python.exe ..\scripts\bootstrap_model_bundle.py` from `backend/` (or from repo root) to package `artifacts/bundle/` with SHA-256-verified `model.joblib`, `run_summary.json`, and 100-row `shap_background_100.npz`, then set `MODEL_BUNDLE_DIR=../artifacts/bundle` in `backend/.env`. Missing or tampered bundles fail closed with `503`.
- `GET /api/v1/assessments/schema` (`200 OK`): Returns the ordered `21`-feature BRFSS schema, domain bounds, choices, and scientific limitations.
- `POST /api/v1/assessments` (`201 Created`): Enforces `get_eligible_assessment_user` (`18+`, `diabetes_care_status == 'none'`, active consents), validates all `21` integer features (`422` on bool/float/range violation), runs `MLInferenceService`, computes interventional log-odds SHAP drivers, and returns a qualified categorical operating-point tier without exposing raw probabilities.
- `GET /api/v1/assessments` & `GET /api/v1/assessments/{assessment_id}` (`200 OK` / `404`): Owner-scoped paginated assessment history and full detail view.
- `GET /api/v1/dashboard/summary` (`200 OK`): Returns resolved pathway, eligibility flags, assessment count, latest categorical tier (or `null` empty state), and pathway-aligned educational notices.

---

## Safe AI Health Coach (`/api/v1/coach`)

- `POST /api/v1/coach/conversations` (`201 Created`): Requires active `privacy_policy` + `ai_coach_disclaimer` consents (`403 MISSING_COACH_CONSENT`), validates optional `assessment_id` ownership (`404 ASSESSMENT_NOT_FOUND`), and records the user's resolved `pathway_mode`.
- `GET /api/v1/coach/conversations` & `GET /api/v1/coach/conversations/{conv_id}/messages` (`200 OK` / `404`): Owner-scoped thread list and ordered message log with citations and safety flags.
- `POST /api/v1/coach/conversations/{conv_id}/messages` (`200 OK` / `403` / `422` / `429` / `503`): Runs deterministic pre-LLM emergency detection, retrieves grounded CDC/NIDDK/ADA/WHO documents, strips PII/raw probabilities before calling `LLMClient`, verifies assistant output against diagnosis/dosing/probability policies, and fails closed with `503 LLM_UNAVAILABLE` if no LLM provider is configured.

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
