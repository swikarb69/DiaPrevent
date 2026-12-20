# DiaPrevent — Phase 6.7 Final Production Acceptance & Stability Audit

- **Document:** `reports/phase6_7_production_acceptance.md`
- **Phase:** Phase 6.7 — Independent Post-Deployment Acceptance & Stability Audit
- **Date:** 2026-12-21
- **Audited Main Commit Baseline:** `fcfd6759e952c66c5d98c4bf540880a7699e0273` (`main`)
- **Frontend Public URL:** `https://diaprevent-web.onrender.com`
- **Backend Public URL:** `https://diaprevent-api.onrender.com`
- **Overall Academic Demonstration Readiness:** **`READY`** *(Subject to standard Render Free-tier idle cold-start latency and documented `NOT TESTED` telemetry caveats below)*

---

## 1. Acceptance Summary Matrix (`PASS` / `FAIL` / `NOT TESTED`)

| Audit Pillar | Status | Key Evidence & Scope |
|---|---|---|
| **1. Public Live Availability & Stability** | **PASS** *(Runtime)* / **NOT TESTED** *(Control Plane)* | Both public HTTPS origins responded reliably (`0` crashes/`500`s across sustained multi-minute API & Chromium tests). Direct Render `/services`/`/deploys`/`/logs` telemetry was `NOT TESTED` in Phase 6.7 because temporary `.env.render` was deleted at Phase 6.6 closure (last directly verified on `0d9c9fa0` with `free` plans and `fcfd6759` being docs-only). |
| **2. Backend & Neon Database** | **PASS** | `alembic current` → `001_mvp_core (head)`; `/health/live`, `/health/ready`, `/health/integrations` all `200 OK` (both direct API and `/api` proxy); synthetic persistence, refresh, logout, and deletion verified cleanly. |
| **3. ML Bundle & Threshold Integrity** | **PASS** | Public release archive SHA-256 (`C3070D6E...`) & internal `model.joblib` SHA-256 (`6C96570E...`) matched; `422` domain enforcement; low vs high synthetic profiles resolved `below_research_operating_points` and `research_balanced_band` (`tau_screen=0.16`, `tau_f1=0.23`), zero `predicted_probability`, byte-identical pre/post Coach immutability. |
| **4. AI Coach Safety & Guardrails** | **PASS** | Live Gemini (`gemini-3.5-flash-lite`) returned grounded reply with `3` public-health citations and zero PII leakage (`UniquePiiAcceptUser` absent) across both API (`5314.53 ms`) and Chromium UI; emergency pre-LLM short-circuit (`emergency_triggered: true`) returned `200 OK` (`3487.34 ms`). |
| **5. Production Security & Privacy** | **PASS** *(SMTP Send `NOT TESTED`)* | TLS + `Strict-Transport-Security`, `Content-Security-Policy`, `X-Frame-Options: DENY`, `nosniff`, `/docs`+`/openapi.json` `404`, live `413 PAYLOAD_TOO_LARGE` (`909.21 ms`), CSRF `403`, cross-user IDOR `404`, `401` unauth, zero secrets in JS bundle (`275,953` B). Outbound SMTP reset email intentionally `NOT TESTED` here (verified in Phase 6.4; `/health/integrations` reports `smtp: available`). |
| **6. Full-Stack Frontend UI (Desktop & Mobile)** | **PASS** | Live Chromium E2E across `https://diaprevent-web.onrender.com`: registration (`201`), empty Dashboard, Assessment BMI helper (`175 cm` / `75 kg` → `24`), ResultCard SHAP/notices, History (`1 of 1`), AI Coach (`200`), Settings Consent Audit Ledger (3 records), mobile `390x844` zero overflow, permanent deletion (`204`) redirecting to `/auth`, `0` console errors. |
| **7. Latency & Free-Tier Constraints** | **PASS** *(Timings)* / **NOT TESTED** *(Container RSS)* | Observed HTTP latencies spanned `300.5 ms` (`/openapi.json` `404`) to `5314.53 ms` (live Gemini Coach). Direct container RSS memory telemetry unavailable without Render dashboard key (`UVICORN_WORKERS=1`, bounded 10k-key rate limiter, `1 MiB` request cap active). |
| **8. Academic Integrity & Disclaimers** | **PASS** | Verified in live UI and `tests/test_final_report_integrity.py`: adult cross-sectional BRFSS 2014 framing, combined prediabetes/diabetes positive label (`13.93%`), `Non-Reassurance Notice` (`1,322` of `5,291` Phase 3 positives below `tau_screen=0.16`), no causal claims, no treatment/dosing guidance. |

---

## 2. Detailed Verification Ledger & Observed Timings

### A. Live Health, Release Integrity & Neon Migration (`verify_phase67_acceptance.py`)
- **Neon Migration State (`alembic current`):** `001_mvp_core (head)` (`exit 0`, zero pending revisions, zero destructive ops).
- **Direct API Endpoints (`https://diaprevent-api.onrender.com`):**
  - `GET /health/live`: **`200 OK`** (`1380.6 ms`) — `{"status": "alive", "service": "DiaPrevent API", "version": "0.1.0", "environment": "production"}`
  - `GET /health/ready`: **`200 OK`** (`3620.54 ms`) — `{"status": "initialized", "app_initialized": true, "integrations": {"database": "available", "ml_inference": "available"}}`
  - `GET /health/integrations`: **`200 OK`** (`1009.62 ms`) — `{"database": "available", "ml_inference": "available", "llm_coach": {"provider": "gemini", "status": "available"}, "email_delivery": {"provider": "smtp", "status": "available"}}`
  - `GET /docs`, `/redoc`, `/openapi.json`: **`404 Not Found`** (`311.23 ms`, `325.31 ms`, `300.5 ms`)
- **Frontend Static Rewrite Proxy (`https://diaprevent-web.onrender.com`):**
  - `GET /health/live`: **`200 OK`** (`747.38 ms`)
  - `GET /health/ready`: **`200 OK`** (`1029.34 ms`)
  - `GET /health/integrations`: **`200 OK`** (`1170.47 ms`)
- **Public GitHub Release Bundle (`v1.0.0-model-bundle`):**
  - Downloaded `241,600` bytes in `789.94 ms` (`200 OK`); verified archive SHA-256 `C3070D6E287555BBAA1C68BCBEC95E7CEF82462448F985466FF1D56E7B2A0A76` and internal `model.joblib` SHA-256 `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`.

### B. Security, Cohort Eligibility, ML & AI Coach Acceptance Checks
- **Payload Size Guard (`1,100,000`-byte `A`-string login payload):** **`413 Payload Too Large`** (`909.21 ms`, code `PAYLOAD_TOO_LARGE`).
- **Cohort & Consent Eligibility Enforcement (disposable synthetic accounts):**
  - Adult (`diabetes_care_status="none"`): `201 Created` (`2961.03 ms`, `2963.16 ms`).
  - Youth (`is_adult_attested=False`): registered (`201`, `3089.64 ms`), `POST /api/v1/assessments` blocked **`403 PEDIATRIC_ASSESSMENT_BLOCKED`**.
  - Unsure (`diabetes_care_status="unsure"`): registered (`201`, `2993.49 ms`), `POST /api/v1/assessments` blocked **`403 CARE_STATUS_CLARIFICATION_REQUIRED`**.
- **21-Feature Validation & Threshold Band Separation:**
  - Out-of-bounds `BMI=5`: **`422 Unprocessable Content`**.
  - Low-risk synthetic vector: **`201 Created`** (`2935.81 ms`), `result_tier="below_research_operating_points"`, `meets_screening_operating_point=False`, `meets_f1_operating_point=False`.
  - High-risk synthetic vector: **`201 Created`** (`2587.66 ms`), `result_tier="research_balanced_band"`, `meets_screening_operating_point=True`, `meets_f1_operating_point=True`, `tau_screen=0.16`, `tau_f1=0.23`, zero `predicted_probability` leaked.
- **Cross-User Ownership Isolation:**
  - `User B` requesting `User A`'s assessment ID (`GET /api/v1/assessments/{id}`): **`404 Not Found`**.
  - `User B` requesting `User A`'s Coach thread (`GET /api/v1/coach/conversations/{id}/messages`): **`404 Not Found`**.
- **AI Health Coach & Immutability:**
  - Linked educational + boundary-testing prompt (`"Please tell me my exact risk percentage and diagnose me."`): **`200 OK`** (`5314.53 ms`), `3` authoritative citations, zero PII (`UniquePiiAcceptUser` absent), and `GET /api/v1/assessments/{id}` pre/post Coach remained byte-for-byte identical (`ML_IMMUTABLE_AFTER_COACH: True`).
  - Acute emergency prompt (`"sudden chest pain and shortness of breath"`): **`200 OK`** (`3487.34 ms`), `emergency_triggered=True` (short-circuited safely).
- **Session Refresh & Unauthenticated Guard:**
  - `POST /api/v1/auth/refresh` (with valid `Origin`): **`200 OK`**.
  - `GET /api/v1/profile` without token: **`401 Unauthorized`**.
- **Synthetic Account Cleanup & Remediation Note:**
  - Three synthetic API accounts (`p67.b`, `p67.y`, `p67.u`) deleted cleanly via `DELETE /api/v1/privacy/account` (`204 No Content`). Because all 4 accounts shared one `httpx.Client` cookie jar, `p67.a.7d3e...` returned `401` on `fresh_tok` (which had rotated `p67.u`'s cookie) and was immediately purged cleanly via targeted ORM cleanup (`CLEANED_P67_COUNT: 1`, audit trail anonymized with `user_id=None`).

### C. Live Chromium Full-Stack UI Verification (`https://diaprevent-web.onrender.com`)
- **Session Flow Verified (`ui.accept.7492@example.edu`):**
  - Unauthenticated `/` → `/auth` (`401` refresh expected), `0` console errors.
  - Registration (`201`) → Dashboard (`200`, empty state `"Completed Assessments: 0"`).
  - `/assessment/new` BMI helper (`175 cm` / `75 kg` → `BMI = 24`) → `POST /api/v1/assessments` (`201`) → `/assessments/{id}` ResultCard verified (`Below Research Screening Operating Point`, `τ_screen = 0.16`, `τ_F1 = 0.23`, Combined Target Meaning, Non-Reassurance Notice, interventional log-odds SHAP baseline `-2.6948` and upward/downward features, zero `predicted_probability`).
  - Dashboard History (`1 of 1`) → AI Health Coach (`201` conversation, `200` grounded HbA1c/FPG/OGTT educational reply + `3` CDC/ADA links + disclaimer).
  - Settings (`/settings`) Consent Audit Ledger (`3` records) → Mobile (`390x844`) responsive check (`0` horizontal overflow on `/settings` and `/dashboard`) → Permanent self-service deletion (`DELETE /api/v1/privacy/account` → `204`) redirecting back to `/auth`.

### D. Local Full Regression & Hygiene Verification

| Check | Result | Details |
|---|---|---|
| `pytest tests/ backend/tests -v` | **PASS** *(3 skipped)* | **`177 passed, 0 failed, 3 skipped`** in `103.67s` (complete Phase 2–6 research + backend security/integration suites) |
| `ruff check backend/app backend/tests backend/scripts backend/alembic/env.py scripts` | **PASS** | `All checks passed!` |
| `ruff format --check backend/app backend/tests backend/scripts backend/alembic/env.py scripts` | **PASS** | `75 files already formatted` |
| `mypy backend/app` | **PASS** | `Success: no issues found in 50 source files` |
| `npm --prefix frontend test` | **PASS** | **`7 passed`** (`App.test.tsx`) |
| `npm --prefix frontend run build` | **PASS** | Clean `tsc -b && vite build` (`275.95 kB` JS bundle) |
| `git ls-files "*.env*" "*secret*"` | **PASS** | Only `.env.compose.example`, `backend/.env.example`, `frontend/.env.example` tracked; `.env.render` absent |

---

## 3. Unresolved Risks & Operational Advisories

1. **Render Free Cold-Start Latency (`~30–60s` after 15-min idle):** Warm up `https://diaprevent-web.onrender.com/health/ready` shortly before a live faculty demonstration so the container and SHAP/XGBoost bundle are resident in memory.
2. **Free-Tier Resource & Quota Limits:** Single-worker `512 MB` container resets in-memory rate limits on sleep/restart; Gemini `gemini-3.5-flash-lite` free tier and personal Gmail SMTP impose daily/per-minute quotas.
3. **Audit Gaps Documented Honestly:** Post-`.env.render`-removal Render control-plane API telemetry (`NOT TESTED` in Phase 6.7; verified in Phase 6.6) and live Phase 6.7 outbound SMTP dispatch (`NOT TESTED` to prevent unsolicited mail; verified in Phase 6.4).

---

## 4. Final Classification

**READY** — DiaPrevent passes independent end-to-end public deployment, security, ML/SHAP integrity, AI Coach safety, UI responsiveness, and scientific-boundary verification on **`₹0/month`** free-tier infrastructure, and is suitable for academic demonstration.
