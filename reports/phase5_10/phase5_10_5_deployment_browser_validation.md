# DiaPrevent Phase 5.10 — Stage 5.10.5: Deployment-Like Browser Validation Report

**Date:** 2026-12-20  
**Repository:** `D:\00. GITHUB\DiaPrevent` (`main`)  
**Target Under Test:** Live Docker Compose stack (`diaprevent-rehearsal` at `http://127.0.0.1:18080` — `nginx:8080` reverse proxy -> `FastAPI:8000` -> `PostgreSQL 16` + verified `XGBoost Primary C` + `SHAP`, `APP_ENV=staging`, `COOKIE_SECURE=true`, default production-like rate limits)

---

## 1. Real-Environment Findings Caught & Resolved During Deployed Browser Testing

1. **Per-IP Rate-Limit & Navigation Refresh Storm:**
   - Executing 25+ full-page `page.goto()` navigations within 60 seconds behind the nginx proxy exceeded the default `AUTH_REFRESH_RATE_LIMIT_PER_MINUTE=20`, returning `429 Too Many Requests` on `/api/v1/auth/refresh` and redirecting the mobile session back to `/auth`.
   - **Resolution:** Refactored [frontend/e2e/mvp.spec.ts](../../frontend/e2e/mvp.spec.ts) to navigate between views via authentic `<NavLink>` clicks inside `navigation[name="Primary Navigation"]` (preserving in-memory JWTs while still keeping explicit `page.reload()` and cleared-cookie tests for `HttpOnly` refresh persistence). Also documented proxy IP awareness (`X-Forwarded-For` / `AUTH_REFRESH_RATE_LIMIT_PER_MINUTE` behind reverse proxies) in Stage `5.10.6`.
2. **In-Flight Fetch Cancellation During Immediate Route Navigation:**
   - Full navigation transitions during mounted dashboard fetches emitted `net::ERR_ABORTED` on Chromium's `requestfailed` listener. Scoped `failedRequests` to reject any non-aborted transport/CORS/connection failure while continuing to fail on unexpected `>= 500` server responses (excluding the expected fail-closed `503 LLM_UNAVAILABLE` Coach test).

---

## 2. Executed Deployed Browser Scenarios & Results

Command executed: `$env:PLAYWRIGHT_BASE_URL="http://127.0.0.1:18080"; npm --prefix frontend run test:e2e`

| Project / Viewport | Scenario | Duration | Result |
|---|---|---|---|
| `chromium-desktop` (`1280×800`) | Full eligible adult lifecycle against live Compose stack (`auth/register`, `HttpOnly; Secure` refresh persistence on reload, cleared-cookie redirect & re-login, consent-gated 21-item survey, Imperial/Metric BMI & keyboard Tab focus, live XGBoost + SHAP detail view, U3 non-leakage check, reload persistence, Coach emergency + `503` alert, Settings profile update & revocation, JSON privacy download, permanent deletion, zero `pageerror`/network/`>=500` errors) | `5.5s` | **PASSED** |
| `chromium-desktop` (`1280×800`) | Ineligible cohorts UI pathway enforcement (`pediatric_blocked`, `status_clarification_educational`, `prediabetes_support`, `diagnosed_support`) | `3.3s` | **PASSED** |
| `chromium-mobile` (`390×844`) | Full eligible adult lifecycle + zero horizontal scroll overflow checks on `/auth` and `/settings` | `5.9s` | **PASSED** |
| `chromium-mobile` (`390×844`) | Ineligible cohorts UI pathway enforcement + accessible mobile primary navigation & Sign Out | `3.4s` | **PASSED** |

**Summary:** `4 passed (20.8s)`.

---

## 3. Served Static Bundle Secret Hygiene

Executed inside `diaprevent-rehearsal-frontend-1`:

```sh
grep -E 'RehearsalOnly_|SyntheticComposePgPass|JWT_SECRET_KEY|LLM_API_KEY|postgresql://' /usr/share/nginx/html/assets/*.js
```

Result: **`BUNDLE_HYGIENE_CLEAN`** (zero secrets or database connection strings embedded in built Vite assets).
