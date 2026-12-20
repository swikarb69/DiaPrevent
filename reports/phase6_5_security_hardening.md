# DiaPrevent — Phase 6.5 Production Security Hardening Report

- **Document:** `reports/phase6_5_security_hardening.md`
- **Phase:** Phase 6.5 — Production Security Audit & Hardening
- **Date:** 2026-12-20
- **Baseline Commit:** `27cab17d551b53c64a75e212cce4edd76e80f340` (`main`)
- **Scope:** Full-stack pre-deployment security audit and targeted remediation across backend (`FastAPI`, `SQLAlchemy`, `Alembic`, `MLInferenceService`, `GeminiLLMClient`, `SmtpEmailTransport`), frontend (`React`/`Vite`/`Nginx`), Render Blueprint (`render.yaml`), container images (`Dockerfiles`), and CI workflow (`.github/workflows/ci.yml`).

---

## 1. 20-Area Security Audit Coverage Matrix

| # | Audit Domain | Files / Controls Reviewed | Status |
|---|---|---|---|
| 1 | Authentication & Password Policy | [`security.py`](../backend/app/core/security.py), [`auth_service.py`](../backend/app/services/auth_service.py) (Argon2id `t=3, m=65536 KiB, p=2`, timing equalization via `DUMMY_PASSWORD_HASH`) | **Strong** |
| 2 | JWT & Access Token Validation | [`security.py`](../backend/app/core/security.py) (pinned `HS256`, `iss`/`aud`/`jti`/`exp`/`iat` required, no PHI/email claims) | **Strong** |
| 3 | Refresh Cookie & Token Family Rotation | [`token_service.py`](../backend/app/services/token_service.py), [`auth.py`](../backend/app/api/routes/auth.py) (`HttpOnly`, `SameSite=Lax`, SHA-256 hashed, reuse family revocation) | **Strong** |
| 4 | CSRF Protection on Cookie Endpoints | [`auth.py`](../backend/app/api/routes/auth.py) (`_verify_cookie_csrf_origin`) | **Hardened (Medium)** |
| 5 | Client IP Resolution Behind Reverse Proxy | [`rate_limit.py`](../backend/app/core/rate_limit.py), [`config.py`](../backend/app/core/config.py), [`render.yaml`](../render.yaml) | **Hardened (High)** |
| 6 | Rate Limiter Memory & Cardinality Safety | [`rate_limit.py`](../backend/app/core/rate_limit.py) (`InMemoryRateLimiter`) | **Hardened (Medium)** |
| 7 | HTTP Payload Size DoS Protection | [`main.py`](../backend/app/main.py), [`config.py`](../backend/app/core/config.py) (`MaxRequestBodySizeMiddleware`) | **Hardened (Medium)** |
| 8 | Security Headers & Cache Policy | [`main.py`](../backend/app/main.py), [`render.yaml`](../render.yaml), [`nginx-security-headers.conf`](../frontend/nginx-security-headers.conf) | **Hardened (Medium)** |
| 9 | Production Config Fail-Closed Gates | [`config.py`](../backend/app/core/config.py) (`_enforce_environment_safety`) | **Strong** |
| 10 | Secret Handling & Structured Logging | [`logging.py`](../backend/app/core/logging.py), `.gitignore`, `backend/.env.example` | **Strong** |
| 11 | SQLAlchemy & Database Security | [`session.py`](../backend/app/db/session.py), [`alembic/env.py`](../backend/alembic/env.py), SQLite FK PRAGMA, masked DSN | **Strong** |
| 12 | Input Schema Strictness (`21` BRFSS Inputs) | [`assessments.py`](../backend/app/schemas/assessments.py) (`extra="forbid"`, `_require_strict_int`, domain bounds) | **Strong** |
| 13 | Authorization, Ownership & Cohort Gates | [`dependencies/auth.py`](../backend/app/api/dependencies/auth.py), [`eligibility_service.py`](../backend/app/services/eligibility_service.py) | **Strong** |
| 14 | ML Bundle & Deserialization Integrity | [`ensure_model_bundle.py`](../backend/scripts/ensure_model_bundle.py), [`ml_service.py`](../backend/app/services/ml_service.py) | **Hardened (Medium)** |
| 15 | Password Reset & SMTP TLS Security | [`password_reset_service.py`](../backend/app/services/password_reset_service.py) (`STARTTLS` + `certifi`, atomic failure revocation) | **Strong** |
| 16 | AI Coach Guardrails & PII Minimization | [`coach_safety.py`](../backend/app/services/coach_safety.py), [`coach_service.py`](../backend/app/services/coach_service.py), [`llm_client.py`](../backend/app/services/llm_client.py) | **Strong** |
| 17 | Privacy Ledger, Export & Hard Deletion | [`consent_service.py`](../backend/app/services/consent_service.py), [`profile_service.py`](../backend/app/services/profile_service.py) | **Strong** |
| 18 | Frontend XSS, Token Storage & CSP | [`AuthContext.tsx`](../frontend/src/context/AuthContext.tsx), [`frontend/index.html`](../frontend/index.html), pattern scan (`0` unsafe sinks) | **Strong** |
| 19 | Container & Runtime Privileges | [`backend/Dockerfile`](../backend/Dockerfile) (`USER diaprevent` UID `10001`), [`nginx.conf`](../frontend/nginx.conf) | **Strong** |
| 20 | CI/CD Pipeline & Dependency Hygiene | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), `npm audit --omit=dev`, `pip list` | **Hardened + Documented** |

---

## 2. Prioritized Security Findings Register & Remediations

### Critical (`0` findings)
None identified.

### High (`1` implemented + `1` dependency advisory triaged)

1. **`SEC-HIGH-01` — Reverse-Proxy Client IP Collapsing Behind Render (`RESOLVED`)**
   - **Location:** [`backend/app/core/rate_limit.py`](../backend/app/core/rate_limit.py), [`backend/app/core/config.py`](../backend/app/core/config.py), [`render.yaml`](../render.yaml)
   - **Risk:** `extract_client_ip(request)` unconditionally returned `request.client.host`. Behind Render's edge/proxy layer, all external users share the ingress proxy socket IP, allowing a single abusive client to lock out all login, registration, and password-reset buckets globally and collapsing IP audit hashes.
   - **Remediation:** Added opt-in `TRUSTED_PROXY_COUNT` (`0..5`, default `0`) to `Settings` (`backend/.env.example`: `0`; `render.yaml` `diaprevent-api`: `"1"`). When `TRUSTED_PROXY_COUNT == 0`, forwarding headers remain strictly ignored. When `TRUSTED_PROXY_COUNT >= 1`, `extract_client_ip` parses right-to-left `X-Forwarded-For` hops validated strictly with `ipaddress.ip_address(...)`, ignoring arbitrary spoofed leftmost entries and malformed values.

2. **`SEC-HIGH-02` — Production `react-router` / `react-router-dom` Advisories (`RESOLVED — Phase 6.5.1`)**
   - **Location:** [`frontend/package.json`](../frontend/package.json), [`frontend/package-lock.json`](../frontend/package-lock.json)
   - **Prior Evidence (`react-router-dom@6.30.6` / `react-router@6.30.6`):** `npm --prefix frontend audit --omit=dev` reported `2 vulnerabilities (1 moderate, 1 high)` across `react-router` (`6.0.0 - 7.18.2`) and `react-router-dom` (`6.0.0-alpha.0 - 7.17.0`), covering `GHSA-wrjc-x8rr-h8h6` (`>=6.0.0 <7.18.0`, Moderate — backslash open redirect in `<Link>`/`useNavigate`, `CVE-2025-68470`), `GHSA-337j-9hxr-rhxg` (`>=6.4.0 <7.18.0`, Moderate — SSR `deserializeErrors()` constructor injection), `GHSA-7m2v-44vx-v55w` (`>=6.4.0 <7.18.3`, Moderate — tab open redirect in `redirect()`), and `GHSA-x8j4-g9rr-8j87` (`>=6.0.0 <7.18.3`, High — ReDoS in `matchPath`/`matchRoutes` trailing-slash handling). No patched React Router v6 release existed (`version-6` dist-tag ended at `6.30.6`).
   - **Remediation:** Upgraded `react-router-dom` cleanly from `^6.28.0` (`6.30.6`) to `^7.18.8` (`7.18.8`, peer-compatible with `react >=18` / `react-dom >=18` / TypeScript `~5.6.3` / Vite `6.4.6`) without `--force`, updated `package-lock.json`, added SPA routing/redirect/reset-token scrubbing regression tests in [`App.test.tsx`](../frontend/src/test/App.test.tsx), and confirmed `npm --prefix frontend audit --omit=dev` now reports **`0` vulnerabilities**.

### Medium (`5` resolved)

3. **`SEC-MED-01` — Unbounded Memory Growth in `InMemoryRateLimiter` (`RESOLVED`)**
   - **Location:** [`backend/app/core/rate_limit.py`](../backend/app/core/rate_limit.py)
   - **Risk:** `self._events` previously retained all `(bucket, key)` deques indefinitely without pruning empty or expired buckets, exposing single-worker Render Free instances (`512 MB` RAM) to gradual memory exhaustion under cardinality spikes.
   - **Remediation:** Bounded `InMemoryRateLimiter` with `max_keys: int = 10_000`, deleted empty expired deques on check, added `_prune_stale_unlocked` eviction of idle buckets past `1 hour`, and enforced LRU eviction if active cardinality hits `max_keys`.

4. **`SEC-MED-02` — Missing HTTP Request Payload Size Cap (`RESOLVED`)**
   - **Location:** [`backend/app/main.py`](../backend/app/main.py), [`backend/app/core/config.py`](../backend/app/core/config.py)
   - **Risk:** Oversized JSON request bodies (declared `Content-Length` or chunked streaming) were unguarded before FastAPI parsing, creating memory-pressure risk on 512 MB free-tier containers.
   - **Remediation:** Added configurable `MAX_REQUEST_BODY_BYTES` (`default=1_048_576` = `1 MiB`, documented in [`backend/.env.example`](../backend/.env.example) and [`render.yaml`](../render.yaml)) and pure-ASGI `MaxRequestBodySizeMiddleware` rejecting invalid `Content-Length` (`400 INVALID_CONTENT_LENGTH`) and oversized `Content-Length` or streamed payloads (`413 PAYLOAD_TOO_LARGE`) with standard `ErrorResponse` JSON and security headers.

5. **`SEC-MED-03` — Cookie CSRF Missing-Header Gap in `staging`/`production` (`RESOLVED`)**
   - **Location:** [`backend/app/api/routes/auth.py`](../backend/app/api/routes/auth.py) (`_verify_cookie_csrf_origin`)
   - **Risk:** Requests to cookie-authenticated `POST /api/v1/auth/refresh` and `POST /api/v1/auth/logout` that omitted both `Origin` and `Referer` previously bypassed origin allowlist validation even in `production`.
   - **Remediation:** Added fail-closed requirement in `staging`/`production` requiring a valid allowlisted `Origin` or `Referer` (matching `CORS_ALLOWED_ORIGINS` or `FRONTEND_BASE_URL`), while retaining header-optional compatibility for non-browser `development`/`test` test clients.

6. **`SEC-MED-04` — Unnecessary `allow_pickle=True` in SHAP Background Loader (`RESOLVED`)**
   - **Location:** [`backend/app/services/ml_service.py`](../backend/app/services/ml_service.py)
   - **Risk:** `np.load(bg_path, allow_pickle=True)` enabled Python pickle deserialization on `shap_background_100.npz`, which only stores a numeric `float64` `(100, 21)` matrix.
   - **Remediation:** Switched to `allow_pickle=False` and verified `artifacts/bundle/shap_background_100.npz` loads cleanly.

7. **`SEC-MED-05` — Static Site HSTS Parity & CI Deployment Script Lint Scope (`RESOLVED`)**
   - **Location:** [`render.yaml`](../render.yaml), [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)
   - **Remediation:** Added `Strict-Transport-Security: max-age=31536000; includeSubDomains` on `/*` for `diaprevent-web` in `render.yaml`, and extended GitHub Actions CI `ruff check` and `ruff format --check` to cover `backend/scripts` and `backend/alembic/env.py`.

### Low & Informational (`2` resolved / triaged)

8. **`SEC-LOW-01` — Host Environment Isolation in `test_coach_api.py` (`RESOLVED`)**
   - Explicitly pinned `LLM_PROVIDER="none"` and `LLM_API_KEY=None` in `_create_test_app()` inside [`backend/tests/test_coach_api.py`](../backend/tests/test_coach_api.py) so host shell Gemini variables never interfere with fail-closed test assertions.
9. **`SEC-INFO-01` — Dev-Only Frontend Tooling Advisories (`TRIAGED — NON-SHIPPED`)**
   - `npm --prefix frontend audit` (full tree including `devDependencies`) reports **`6 vulnerabilities (3 moderate, 3 critical)`** strictly inside local/CI test and bundler development tooling (`tinypool <=2.1.1` [`GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`], `@vitest/mocker <=4.1.11` [`GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`], nested `esbuild <=0.24.2` [`GHSA-67mh-4wv8-2f99`], nested `vite <=6.4.5`, `vite-node <=2.2.0-beta.2`, and `vitest <=4.1.10`). Fixing these automatically requires a breaking major bump to `vitest@5.1.2`. None of these packages are bundled into the static `frontend/dist/` output served in production (`npm --prefix frontend audit --omit=dev` = **`0` vulnerabilities**); Vite dev server is never exposed publicly.

---

## 3. Dependency Audit, Secret Hygiene & Research Checksums

- **Tracked `.env` / Secret Check (`git ls-files "*.env*" "*secret*"`):** Only placeholder templates tracked (`.env.compose.example`, `backend/.env.example`, `frontend/.env.example`). Real `backend/.env` and `.env.local` remain ignored and untouched.
- **Python Package Vulnerability Check (`pip-audit`, isolated temporary `PYTHONPATH`):**
  - Scanned all **`143` resolved direct and transitive `.venv` packages** (`pip freeze`) via isolated `pip-audit`: **`0` vulnerabilities found, `0` skipped**.
  - Scanned all **`56` resolved packages for `backend/requirements.txt`** via isolated `pip-audit`: **`0` vulnerabilities found**.
  - Zero production Python dependency modifications or `pip-audit` additions were needed in `backend/requirements.txt`.
- **Frontend Production Audit (`npm --prefix frontend audit --omit=dev`):** **`0` vulnerabilities** (`256` total packages audited across dependency tree).
- **Source Pattern Scan (`backend/app`, `backend/scripts`, `frontend/src`):** Zero occurrences of `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `eval(`, `pickle.`, `yaml.load(`, `verify=False`, `shell=True`, or `localStorage`/`sessionStorage` token storage.
- **Research Data & Model Integrity (Unmodified):**
  - `data/raw/diabetes_health_indicators.csv` SHA-256: `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`
  - `artifacts/bundle/model.joblib` SHA-256: `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`
  - `artifacts/bundle/run_summary.json` SHA-256: `ABE4ABDA2EBCBC2F0C9554836BAE95AE50FB077A49A223E19F88DB2D62229565`
  - `artifacts/bundle/shap_background_100.npz` SHA-256: `02A3DC3367B547A15F28F04D6E837630EDFC6A6128B3C8BA58E361F1CE2FB71A`

---

## 4. Verification Summary

| Check | Result | Scope / Notes |
|---|---|---|
| `ruff check backend/app backend/tests backend/scripts backend/alembic/env.py scripts` | **PASS** | `All checks passed!` |
| `ruff format --check backend/app backend/tests backend/scripts backend/alembic/env.py scripts` | **PASS** | `75 files already formatted` |
| `mypy backend/app` | **PASS** | `Success: no issues found in 50 source files` |
| `pytest backend/tests -v` | **PASS** *(3 skipped)* | **`121 passed, 0 failed, 3 skipped`** (including `3` new regression tests in `test_security_headers.py`) |
| `npm --prefix frontend audit --omit=dev` | **PASS** | **`0` vulnerabilities** (`react-router-dom@7.18.8`) |
| `pip-audit` *(isolated temp dir, frozen `.venv` + `backend/requirements.txt`)* | **PASS** | **`0` vulnerabilities** (`143` frozen packages / `56` requirement packages) |
| `npm --prefix frontend test` | **PASS** | **`7` passed** (`App.test.tsx`, including protected route redirect, reset query scrubbing, and nav flow) |
| `npm --prefix frontend run build` | **PASS** | Clean `tsc -b && vite build` production bundle (`dist/`) |
| `git diff --check` | **PASS** | Zero whitespace or conflict markers |

---

## 5. Pending Boundary Compliance

- **GitHub Model Release (`v1.0.0-model-bundle`):** Still deferred (`0` releases published); ready for Phase 6.6 upon explicit authorization.
- **Render Cloud Deployment:** Still deferred pending Phase 6.6 authorization.
