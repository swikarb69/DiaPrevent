# DiaPrevent Phase 5.9 — Stage 5.9.5: Production Security & Configuration Audit

**Date:** 2026-12-19  
**Repository:** `D:\00. GITHUB\DiaPrevent` (`main`)  
**Scope:** Application configuration, HTTP security headers, OpenAPI exposure, authentication/CSRF controls, logging/PII redaction, ML bundle integrity, and backend/frontend dependency vulnerability triage.

---

## 1. Executive Summary

DiaPrevent's core authentication, consent gating, redaction logging, and fail-closed production configuration are sound. During Stage 5.9.5, three concrete production-hardening gaps were identified and closed:

1. Added HTTP security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Strict-Transport-Security` in `staging`/`production`, plus `Cache-Control: no-store`, `Pragma: no-cache`, and `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` on `/api/v1/*`).
2. Disabled `/openapi.json` alongside `/docs` and `/redoc` when `APP_ENV == "production"`.
3. Enforced fail-closed `DATABASE_URL` presence in `Settings` when `APP_ENV == "production"` (already rejecting SQLite).

Frontend `npm audit` identified **2 runtime (`react-router` / `react-router-dom`)** and **6 dev-only (`vitest` / `vite` / `esbuild` / `tinypool`)** advisories; all are classified below with risk justification.

---

## 2. Findings Classification & Remediations

| ID | Severity | Area | Finding / Risk | Status & Action Taken |
|---|---|---|---|---|
| `SEC-01` | **Medium** | HTTP Headers ([main.py](../../backend/app/main.py)) | API and health responses did not emit browser hardening headers (`X-Content-Type-Options`, `X-Frame-Options`, `HSTS`, or `Cache-Control: no-store` for sensitive `/api/v1/*` payloads). | **FIXED:** Added header hardening middleware + unit tests in [test_security_headers.py](../../backend/tests/test_security_headers.py). |
| `SEC-02` | **Low** | API Schema Exposure ([main.py](../../backend/app/main.py)) | `/docs` and `/redoc` were hidden in `production`, but `/openapi.json` remained enabled (`openapi_url` default). | **FIXED:** Set `openapi_url=None` when `APP_ENV == "production"`. |
| `SEC-03` | **Medium** | Production Config ([config.py](../../backend/app/core/config.py)) | `APP_ENV="production"` rejected SQLite URLs when `DATABASE_URL` was supplied, but permitted `DATABASE_URL=None`. | **FIXED:** `Settings._enforce_environment_safety` now rejects missing `DATABASE_URL` in `production` (`ValidationError`). |
| `SEC-04` | **Low / Accepted for v1** | Runtime Frontend Dependencies ([frontend/package.json](../../frontend/package.json)) | `npm audit --omit=dev` flagged `react-router` (High: open-redirect via backslash/tab in SSR/dynamic redirects, SSR `deserializeErrors()` constructor injection, ReDoS trailing-slash) and `react-router-dom` (Moderate), remediation requires breaking v7 major upgrade (`react-router-dom@7.18.8`). | **TRIAGED (MONITORED):** DiaPrevent is a static client-only SPA without React Router SSR hydration (`deserializeErrors` unused), and all `<Link>`/`navigate` targets are static internal paths. Tracked for post-MVP v7 migration. |
| `SEC-05` | **Informational** | Dev/Test Dependencies ([frontend/package.json](../../frontend/package.json)) | 6 advisories inside `vitest` 2.x (`vitest`, `vite`, `esbuild`, `vite-node`, `@vitest/mocker`, `tinypool`), triggered by Vitest dev server / test runner only and excluded from production `dist/` bundles and Docker runtime. | **TRIAGED (DEV-ONLY):** Not shipped to production; CI/local use only on `127.0.0.1`. |
| `SEC-06` | **Informational** | Python CVE Tooling | `pip-audit` is not installed in offline `.venv`; exact production package versions verified (`fastapi 0.168.1`, `starlette 1.10.0`, `uvicorn 0.58.0`, `pydantic 2.14.4`, `alembic 1.20.1`, `argon2-cffi 25.1.0`, `httpx 0.29.0`, `shap 0.51.0`, `xgboost 3.2.0`, `scikit-learn 1.9.1`). | **DOCUMENTED:** Recommended adding `pip-audit` in CI security scanning step when online runner is active. |

---

## 3. Verified Security Controls Checklist

- **Secrets & Repository Hygiene:** Zero `.env` files, private keys, database files, raw datasets, or `.joblib` models exist in `git ls-files`. Only `.env.example` placeholder templates are tracked.
- **Password & Token Security:** Passwords hashed via Argon2id (`argon2-cffi 25.1.0`, 12–128 char bounds); access tokens are short-lived HS256 JWTs stored strictly in JS memory (`localStorage`/`sessionStorage` lengths confirmed `0` in Playwright); refresh tokens use single-use rotation stored in SHA-256 hashed form inside `auth_sessions` and delivered via `HttpOnly; SameSite=Lax; Path=/api/v1/auth` cookies (`Secure=True` default in `staging`/`production`).
- **CSRF Protection:** Cookie-authenticated `/refresh` and `/logout` validate `Origin` / `Referer` allowlist (`CSRF_ORIGIN_MISMATCH`).
- **PII & Credential Redaction:** Structured JSON logger strips Bearer tokens, passwords, DB URL credentials, `email`, and `inputs_json` survey fields (`test_config.py`).
- **ML Artifact Integrity:** `MODEL_BUNDLE_DIR` requires SHA-256 manifest match (`6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`); `scripts/bootstrap_model_bundle.py` and app startup fail closed on mismatch.
- **Frontend Reverse-Proxy CSP:** Tight production nginx `Content-Security-Policy` (`default-src 'self'`, `connect-src 'self'`, `frame-ancestors 'none'`) configured in Stage 5.9.6 alongside SPA reverse-proxy rules.

---

## 4. Verification Evidence (After Edits)

- `.venv\Scripts\python.exe -m pytest backend/tests/test_config.py backend/tests/test_health.py backend/tests/test_security.py backend/tests/test_security_headers.py backend/tests/test_password_reset.py -v`: **36 passed** (`10.30s`).
- `.venv\Scripts\python.exe -m ruff check backend/app backend/tests`: **All checks passed!**
- `.venv\Scripts\python.exe -m ruff format --check backend/app backend/tests`: **70 files already formatted**.
- `.venv\Scripts\python.exe -m mypy backend/app`: **Success: no issues found in 50 source files**.
