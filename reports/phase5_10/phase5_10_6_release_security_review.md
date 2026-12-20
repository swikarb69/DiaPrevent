# DiaPrevent Phase 5.10 — Stage 5.10.6: Release Security & Reliability Review

**Date:** 2026-12-20  
**Repository:** `D:\00. GITHUB\DiaPrevent` (`main`)

---

## 1. Review Summary

Inspected and probed DiaPrevent's application configuration, container runtime permissions, reverse proxy, database persistence, secret management, error envelopes, logging redaction, eligibility boundaries, and dependency vulnerability state as an operational pre-exposure review.

**Critical / High Unmitigated Findings:** `0`  
**Medium Findings:** `2`  
**Low Findings:** `2`  
**Informational Findings:** `2`

---

## 2. Findings & Classifications

| ID | Severity | Area | Finding & Impact | Current Mitigation & Action Required Before Public Exposure |
|---|---|---|---|---|
| `REL-SEC-01` | **Medium** | Reverse-Proxy Client IP & Multi-Worker Rate Limiting ([rate_limit.py](../../backend/app/core/rate_limit.py), [backend/Dockerfile](../../backend/Dockerfile)) | `extract_client_ip` intentionally reads `request.client.host` without trusting arbitrary forwarding headers, and `InMemoryRateLimiter` uses process-local memory. Behind `frontend` nginx (`172.21.0.4`), all unauthenticated `/register`, `/login`, and `/refresh` calls share nginx's bridge IP (observed during rapid E2E runs triggering `429`), and multiple replicas would not share counters. | Safe against header spoofing for single-worker deployment. Before multi-user public scaling, configure trusted proxy CIDR forwarding (`--proxy-headers --forwarded-allow-ips`) and a shared Redis store. |
| `REL-SEC-02` | **Medium** | TLS Termination & SMTP Delivery ([docker-compose.yml](../../docker-compose.yml), [password_reset_service.py](../../backend/app/services/password_reset_service.py)) | Compose maps port `8080` over plain HTTP (requiring an upstream TLS terminator in production to satisfy `COOKIE_SECURE=true` and HSTS), and production password resets default to `DeferredProductionEmailSink` (no outbound SMTP configured). | Deploy behind an HTTPS reverse proxy / load balancer and wire SMTP credentials before enabling self-service public password resets. |
| `REL-SEC-03` | **Low** | Frontend Runtime Dependencies (`npm audit --omit=dev`) | `react-router` (`6.0.0 - 7.18.2`, High) and `react-router-dom` (`6.0.0-alpha.0 - 7.17.0`, Moderate) carry advisories (SSR `deserializeErrors`, backslash/tab redirect paths, ReDoS trailing slash) remediable only via breaking v7 upgrade (`7.18.8`). | Static Vite client-only SPA uses zero React Router SSR hydration and only static internal route paths. Track v7 migration post-MVP. |
| `REL-SEC-04` | **Low** | Frontend Dev/Test Dependencies (`npm audit`) | 6 advisories confined to `vitest` 2.x (`vitest`, `vite`, `esbuild`, `vite-node`, `@vitest/mocker`, `tinypool`). | Excluded from multi-stage runtime image (`diaprevent-rehearsal-frontend`, `74MB`); dev/CI only. |
| `REL-INF-01` | **Informational** | Backend Image Size & Lockfile Pinning ([backend/requirements.txt](../../backend/requirements.txt), [backend/Dockerfile](../../backend/Dockerfile)) | `backend/requirements.txt` uses bounded ranges (`>=,<`) and includes `pytest`, `ruff`, `mypy`, plus upstream `xgboost` CUDA wheels (`nvidia_nccl_cu12`), resulting in a `2.38GB` backend image. | Split `requirements-prod.txt` / `requirements-dev.txt` with hashed versions and CPU-only wheels prior to registry publishing. |
| `REL-INF-02` | **Informational** | Automated Off-Host Database Backups | Disposable PostgreSQL volume persistence passed container-restart testing, but scheduled off-host encrypted `pg_dump` backups and restore drills are external to the Compose file. | Configure automated backup jobs + restore verification on the target host prior to live user traffic. |

---

## 3. Verified Live Container & Security Control Probes

Executed directly against `diaprevent-rehearsal-backend` container and `http://127.0.0.1:18080`:

- **Production Weak JWT Rejected:** `APP_ENV=production JWT_SECRET_KEY=changeme` -> `ValidationError`, exit code `1`.
- **Production SQLite Rejected:** `APP_ENV=production DATABASE_URL=sqlite:///./bad.db` -> `ValidationError`, exit code `1`.
- **Production OpenAPI / Docs Hidden & Missing ML Bundle Fail-Closed:** `APP_ENV=production MODEL_BUNDLE_DIR=/nonexistent` -> `GET /docs` (`404`), `GET /openapi.json` (`404`), `GET /health/ready` (`503`, `{'database': 'unavailable', 'ml_inference': 'unavailable'}`).
- **Container Privilege Least-Privilege:** `backend` runs as `uid=10001(diaprevent)`; `frontend` runs as `uid=101(nginx)`; `/app/bundle` mounted `:ro`.
- **HTTP Headers Verified:** Nginx (`/, /dashboard, /assets/`) and FastAPI (`/api/v1/*`) emit `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin`, tight frontend `Content-Security-Policy`, and `Cache-Control: no-store` on `/api/v1/*`.
- **Owner-Scoped Isolation & Adult Eligibility:** Cross-user access returns `404` on both assessments and coach conversations (PostgreSQL-verified); `<18`, `unsure`, `prediabetes`, and `diagnosed` cohorts are blocked server-side and routed to educational pathways.
- **Zero Secrets in Bundle or Logs:** `BUNDLE_HYGIENE_CLEAN` confirmed in `/usr/share/nginx/html/assets/*.js`; backend logs contain zero passwords, JWTs, signing keys, DB passwords, or raw survey values.
