# DiaPrevent — Final System Architecture (Live Production & Local Stack)

- **Document:** `docs/handover/final_system_architecture.md`
- **Phase:** Phase 6.8 — Final Project Handover & Closure
- **Production URLs:** Frontend `https://diaprevent-web.onrender.com` | Backend `https://diaprevent-api.onrender.com`

---

## 1. Component Architecture

DiaPrevent separates a zero-secret client SPA (`frontend/`) from a modular FastAPI monolith (`backend/app/`) organized into strict layers (`api/routes -> schemas -> services -> db/models`).

```mermaid
flowchart TB
    User["Adult User / Evaluator<br/>(Desktop or Mobile Browser)"] -->|"HTTPS + HSTS + CSP"| Web["Render Static Site: diaprevent-web<br/>React 18 + TypeScript + Vite 6 + React Router 7.18.8"]

    Web -->|"Same-Origin Rewrite (/api/*, /health/*)"| Edge["FastAPI Edge Middleware<br/>CORS Allowlist + X-Request-ID + MaxBody (1 MiB) + Security Headers"]

    Edge --> AuthRoutes["/api/v1/auth<br/>Argon2id, JWT, Rotating Cookie, Reset"]
    Edge --> ProfileRoutes["/api/v1/profile & /privacy<br/>Consents, Export, Deletion"]
    Edge --> AssessRoutes["/api/v1/assessments & /dashboard<br/>Eligibility Gate (18+, none) + 21-Item Intake"]
    Edge --> CoachRoutes["/api/v1/coach<br/>Consent Gate + Guardrails"]
    Edge --> HealthRoutes["/health/live, /ready, /integrations"]

    AssessRoutes --> MLSvc["MLInferenceService<br/>XGBoost Primary C + TreeSHAP (allow_pickle=False)"]
    CoachRoutes --> CoachSvc["CoachService + CoachSafety<br/>Pre-LLM Triage + PII Scrub + Post-Filter"]
    CoachSvc --> RAGSvc["Static CDC / NIDDK / ADA / WHO Corpus"]
    CoachSvc -->|"HTTPS (x-goog-api-key)"| Gemini["Google Gemini API<br/>(gemini-3.5-flash-lite)"]
    AuthRoutes -->|"STARTTLS :587 (certifi)"| SMTP["Gmail SMTP Relay<br/>(Password Reset Emails)"]

    AuthRoutes & ProfileRoutes & AssessRoutes & CoachRoutes --> DB[("Neon Free PostgreSQL<br/>001_mvp_core (10 MVP Tables)")]
    MLSvc --> Bundle[("Verified /app/bundle<br/>SHA-256 Pinned Artifacts")]
```

---

## 2. Frontend-to-Backend Request & Proxy Flow

`frontend` compiles with `VITE_API_BASE_URL=""`, keeping all API calls relative (`/api/v1/*`, `/health/*`). On Render (`render.yaml`), `diaprevent-web` rewrites `/api/*` and `/health/*` over HTTPS to `diaprevent-api.onrender.com`, allowing `HttpOnly; Secure; SameSite=Lax` refresh cookies to stay strictly first-party while enforcing `TRUSTED_PROXY_COUNT=1` and `Origin`/`Referer` verification on cookie POST routes.

```mermaid
sequenceDiagram
    participant B as Browser (https://diaprevent-web.onrender.com)
    participant W as Render Static Proxy (/api/*)
    participant M as FastAPI Middleware (MaxBody + CORS + Context)
    participant R as API Route + RateLimiter

    B->>W: POST /api/v1/auth/login (Origin: diaprevent-web.onrender.com)
    W->>M: Proxied HTTPS + X-Forwarded-For
    M->>M: Check Content-Length / Stream <= 1 MiB (413 if exceeded)
    M->>R: Attach X-Request-ID, extract rightmost trusted IP
    R->>R: InMemoryRateLimiter (max 10k LRU keys, 5/min/IP)
    R-->>M: JSON Response / ErrorResponse
    M-->>W: Add HSTS, CSP (default-src 'none'), Cache-Control: no-store
    W-->>B: HTTPS Response
```

---

## 3. Authentication & Session Lifecycle

- Access tokens (`HS256`, `15`-min TTL, minimal claims `sub`, `jti`, `iss`, `aud`, `iat`, `exp`, `type="access"`) live **strictly in React memory** (`AuthContext`).
- Refresh tokens (`256`-bit CSPRNG opaque strings stored as SHA-256 hashes in `auth_sessions`) travel via `HttpOnly; Secure; SameSite=Lax; Path=/api/v1/auth` cookies.

```mermaid
sequenceDiagram
    actor U as User
    participant FE as React AuthContext
    participant API as /api/v1/auth
    participant DB as Neon PostgreSQL

    U->>FE: Register / Login (12..128 char password)
    FE->>API: POST /login (Origin allowlisted)
    API->>DB: Verify Argon2id hash (or dummy hash on unknown email)
    API->>DB: Insert auth_sessions (token_family_id, refresh_hash) + audit_events
    API-->>FE: 200 Access JWT (body) + Set-Cookie (HttpOnly refresh)

    Note over FE,API: Page Reload / Access Token Expiry
    FE->>API: POST /auth/refresh (Cookie + Origin)
    API->>API: Validate Origin/Referer against CORS_ALLOWED_ORIGINS & FRONTEND_BASE_URL
    API->>DB: Atomic CAS update revoked_at on matching refresh_hash
    alt Token already revoked (Reuse Attack)
        API->>DB: Revoke entire token_family_id
        API-->>FE: 401 TOKEN_REVOKED_OR_EXPIRED
    else Valid Unrevoked Session
        API->>DB: Issue rotated refresh_hash in same family
        API-->>FE: 200 Fresh Access JWT + New Set-Cookie
    end
```

---

## 4. ML Assessment Lifecycle (Cohort-Gated & Non-Diagnostic)

```mermaid
flowchart LR
    Req["POST /api/v1/assessments"] --> Auth["Verify Bearer JWT"]
    Auth --> Gate{"Eligibility Dependency<br/>is_adult=True AND care_status=='none'<br/>AND privacy + research_ml consents?"}
    Gate -- "No" --> Block["403 Pathway Redirect<br/>(pediatric / unsure / prediabetes / diagnosed / missing consent)"]
    Gate -- "Yes" --> Schema["Pydantic Strict Validation<br/>Exact 21 integer BRFSS bounds (422 on error)"]
    Schema --> Ready{"MLInferenceService<br/>readiness == available?"}
    Ready -- "No" --> Fail503["503 MODEL_ARTIFACT_UNAVAILABLE"]
    Ready -- "Yes" --> Infer["XGBoost Primary C predict_proba + TreeSHAP"]
    Infer --> Band["Map p against frozen thresholds<br/>tau_screen=0.16, tau_f1=0.23"]
    Band --> Save["Persist assessments + assessment_results<br/>(pin artifact_sha256)"]
    Save --> Out["Return 201 AssessmentResultOut<br/>(suppress predicted_probability, show tier + disclaimers + SHAP)"]
```

---

## 5. AI Coach Lifecycle & Safety Guardrails

```mermaid
flowchart TD
    Msg["POST /coach/conversations/{id}/messages"] --> Consent{"ai_coach_disclaimer<br/>accepted?"}
    Consent -- "No" --> Block403["403 MISSING_COACH_CONSENT"]
    Consent -- "Yes" --> RedFlag{"Deterministic Pre-LLM<br/>Emergency Check"}
    RedFlag -- "Urgent Symptoms / Crisis" --> Emerg["200 Short-Circuit:<br/>911 / Urgent Care Notice (LLM Not Called)"]
    RedFlag -- "Safe Topic" --> Scrub["PII Stripping + Build Minimized Context<br/>(Tier + Survey Labels + SHAP Only)"]
    Scrub --> RAG["Static CDC / NIDDK / ADA / WHO RAG"]
    RAG --> LLM["GeminiLLMClient (gemini-3.5-flash-lite, 15s timeout)"]
    LLM -- "HTTP 429 / Timeout / Key Error" --> Fail503["503 LLM_UNAVAILABLE (No Reply Stored)"]
    LLM -- "Reply Returned" --> PostFilter{"Post-LLM Diagnosis /<br/>Medication Dosing Filter"}
    PostFilter -- "Violation" --> SafeFallback["Replace with Safe Grounded Refusal + Disclaimers"]
    PostFilter -- "Safe" --> SaveMsg["Persist Messages + Citations -> 200 OK"]
```

---

## 6. Database Persistence (`001_mvp_core`)

Ten Core MVP tables reside in Neon PostgreSQL (`delicate-term-83448754` / `production`) managed via Alembic `001_mvp_core` (`DATABASE_URL_UNPOOLED` for migrations; pooled `DATABASE_URL` for runtime):

- **Identity & Auth:** `users`, `auth_sessions`, `password_reset_tokens`
- **Consent & Eligibility:** `user_profiles`, `user_consents` (append-only ledger)
- **Research Assessment Store:** `assessments` (21-feature JSON snapshot), `assessment_results` (model SHA-256, frozen `0.16`/`0.23` cutoffs, qualified tier, SHAP JSON, internal `predicted_probability` omitted from outward responses)
- **AI Coach & Audit:** `coach_conversations`, `coach_messages`, `audit_events` (`user_id` set `NULL` on account deletion)

*(Secondary tracking/report upload tables `002_secondary_tracking` remain deferred per approved MVP scope.)*

---

## 7. Model Bundle Verification Flow (`ensure_model_bundle.py`)

```mermaid
flowchart LR
    Boot["Container start.sh"] --> Check{"Verify /app/bundle<br/>4 files + SHA-256 match?"}
    Check -- "Present & Valid" --> Migrate["alembic upgrade head"]
    Check -- "Missing" --> URL{"HTTPS Download URL set?"}
    URL -- "No" --> Warn["Fail-Closed Warning -> /health/ready 503"]
    URL -- "Yes (HTTPS)" --> Stream["Stream <= 25 MB archive"]
    Stream --> ZipSHA["Verify Archive SHA-256<br/>C3070D6E...2A0A76"]
    ZipSHA --> Extract["TarSlip-Safe Extraction (Regular Files Only)"]
    Extract --> FileSHA["Verify Per-File SHA-256<br/>model.joblib 6C96570E...EAAEF"]
    FileSHA --> Migrate --> Server["exec uvicorn app.main:app --workers 1"]
```

---

## 8. Live Deployment Topology (`₹0 / Month`)

| Tier / Provider | Service / Resource | Public Address / Plan | Security Boundary |
|---|---|---|---|
| **Edge Static CDN** | Render (`diaprevent-web`) | `https://diaprevent-web.onrender.com` (`Free`) | HSTS, CSP, XFO, `/api/*` + `/health/*` TLS rewrite |
| **Application Container** | Render Docker (`diaprevent-api`) | `https://diaprevent-api.onrender.com` (`Free`, 512 MB, 1 worker) | Non-root UID `10001`, `/docs` off, 1 MiB body limit, `TRUSTED_PROXY_COUNT=1` |
| **Artifact Registry** | GitHub Releases (`v1.0.0-model-bundle`) | `github.com/swikarb69/DiaPrevent/releases/tag/v1.0.0-model-bundle` (`Free`) | Public read-only asset verified via pinned SHA-256 at boot |
| **Managed PostgreSQL** | Neon (`delicate-term-83448754`) | `production` branch (`Free`) | TLS `sslmode=require`, pooled runtime + unpooled migration URLs in Render secrets |
| **External APIs** | Google Gemini & Gmail SMTP | `gemini-3.5-flash-lite` & `smtp.gmail.com:587` (`Free`) | Keys strictly in Render secret store; verified TLS (`certifi`) |
