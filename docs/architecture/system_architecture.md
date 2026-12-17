# DiaPrevent — System Architecture & Technology Stack

**Document:** `docs/architecture/system_architecture.md`  
**Status:** Phase 4 — Product Architecture & Technical Design (Pre-Implementation, Review-Corrected)

---

## 1. Technology Stack Evaluation & Selection

DiaPrevent adopts a **cleanly modularized monolith** with strict internal service boundaries—avoiding distributed microservices or message-broker overhead while preserving clean seams for future expansion.

| Layer | Recommended Choice | Alternatives Considered | Rationale for Recommendation |
|---|---|---|---|
| **Frontend** | **React 18 + TypeScript + Vite + Tailwind CSS** | Next.js (SSR), Streamlit, Vue 3 | Clean client SPA decoupling from Python API; TypeScript types align cleanly with FastAPI OpenAPI schemas; accessible WCAG 2.1 AA form UI without Next.js dual-runtime auth complexity. |
| **Backend API** | **Python 3.11 + FastAPI + Pydantic v2** | Django/DRF, Flask, Node/Express | Matches existing `.venv` Python `3.11.15` research codebase seamlessly; FastAPI enforces strict Pydantic validation for the `21` BRFSS predictors and wraps `scikit-learn`/`xgboost`/`shap` natively. |
| **Database & Migrations** | **PostgreSQL 16 (Staging/Prod)** + **SQLite (Local Dev)** via **SQLAlchemy 2.0 + Alembic** | MongoDB, raw SQL | ACID transactions, foreign keys, and check constraints for health records. Two clean migration stages: `001_mvp_core` (`10` MVP tables) and `002_secondary_tracking` (`5` Secondary tables). *(Use `JSONB().with_variant(JSON(), "sqlite")`.)* |
| **ML Inference** | **In-process `MLInferenceService`** loading frozen `XGBoost Primary C` `.joblib` pipeline | Separate TorchServe microservice, ONNX rewrite | Low-latency (`< 150 ms` incl. SHAP) single-row execution with **exact preprocessor parity** (`ColumnTransformer` + `XGBoost 3.2.0` + `SHAP 0.51.0`). Fresh clones missing `.joblib` fail closed (`503`). |
| **AI Coach & RAG (`U1`)** | **Configurable `LLMClient` provider abstraction** (initial configurable cloud provider with user consent + data minimization; `Ollama` optional future provider) + **Local Curated Knowledge Store** | Hardcoded vendor SDK, Pinecone cloud DB | Cleanly swaps providers behind a narrow Python protocol while enforcing strict citations over vetted CDC/NIDDK/ADA educational snippets (`< 500` chunks) and deterministic pre/post safety filters. |
| **Email Transport (`U4`)** | **`EmailTransport` abstraction**: Dev-only email sink (`ENV=local`) $\to$ configurable production `SMTP` | Mandatory third-party SaaS lock-in | Keeps local development zero-config while supporting standard SMTP credentials in production without storing plaintext reset tokens in DB. |
| **Report Processing (`U5`)** | **Secondary Extension:** `ReportExtractionAdapter` interface (**actual OCR deferred**) triggered via `FastAPI BackgroundTasks` + mandatory human confirmation | Immediate Tesseract/VLM pipeline, Celery + Redis | Preserves clean upload/extraction/verification seams without adding OCR binaries or Redis/Celery brokers to initial MVP delivery. |
| **File Storage** | **`StorageBackend` abstraction**: Local private volume (`Docker/dev`) $\to$ S3-compatible private bucket (`prod`) | DB BLOBs, public static folders | Keeps uploaded binaries out of SQL backups and guarantees files are only served via owner-authenticated API streaming. |
| **Infrastructure** | **Docker + Docker Compose** (`web`, `api`, `db`) + `.env` `BaseSettings` | Kubernetes, Serverless functions | Single-command reproducible deployment with environment-isolated secrets and health checks. |

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    User["User / Guardian<br/>(Browser SPA)"] -->|"HTTPS / TLS"| Web["Frontend: React + TypeScript + Vite<br/>(Auth UI, 21-Item Survey, Basic Dashboard, Coach UI)"]

    Web -->|"REST JSON + Bearer JWT / Refresh Cookie"| API["FastAPI Modular Monolith (Python 3.11)"]

    subgraph CoreMVP["Core First MVP Modules (M1-M5)"]
        Auth["Auth & Lifecycle Module<br/>(Argon2id, Rotating Refresh, Dev/SMTP Reset, Export/Delete)"]
        Prof["Profile & Eligibility Gate<br/>(18+ & No Known Prediabetes/Diabetes Check)"]
        AssessSvc["Assessment Orchestrator<br/>(21-Feature Bounds, Research Operating Points, History)"]
        MLSvc["MLInferenceService<br/>(SHA-256 Verified XGBoost Primary C + Single-Row SHAP)"]
        CoachSvc["AICoachService + Safety Guardrails<br/>(Consent Gate, Red-Flag Detector, Citation Check)"]
        RAGSvc["Trusted Knowledge Retriever<br/>(Vetted CDC / NIDDK / ADA Chunks)"]
        Audit["Audit & Redacted Logging Middleware"]
    end

    subgraph SecondaryExt["Secondary Extension Modules (S1-S2)"]
        MeasSvc["Manual Health Measurements Service"]
        RepSvc["Medical Report Service<br/>(Private Upload + Deferred OCR Adapter + User Confirm)"]
        LifeSvc["Basic Activity & Sleep Service"]
    end

    API --> Auth & Prof & AssessSvc & CoachSvc & Audit
    API -.-> MeasSvc & RepSvc & LifeSvc
    AssessSvc --> MLSvc
    CoachSvc --> RAGSvc
    CoachSvc -.->|"Minimized Non-PII Summary"| AssessSvc

    Auth & Prof & AssessSvc & CoachSvc & Audit --> DB[("PostgreSQL 16 / Dev SQLite<br/>10 MVP + 5 Secondary Tables")]
    MeasSvc & RepSvc & LifeSvc --> DB
    MLSvc --> Artifacts[("Model Bundle Store<br/>Bootstrap/Local Build - Gitignored<br/>model.joblib + run_summary.json + shap_bg_100")]
    RepSvc --> ObjStore[("Private File Storage<br/>(UUID Keys, Never Public URLs)")]
    CoachSvc -->|"Consent-Gated, Minimized Prompt"| LLM["Configurable Cloud LLM Provider<br/>(LLMClient; Ollama Optional Future)"]
    RAGSvc --> KB[("Static Curated Knowledge Corpus")]
```

---

## 3. Component Responsibilities & Data Flows

1. **Frontend SPA (`React + TypeScript`):** Renders forms, basic dashboard charts, categorical experimental result cards, non-reassurance disclaimers, and AI Coach chat. Contains **zero** ML weights, **zero** probability threshold logic, and **zero** medical decision rules.
2. **FastAPI Edge (`API + Middleware`):** Enforces CORS, rate limits, request size limits, security headers, Pydantic domain validation, owner-scoped authorization, and PII-safe JSON logging.
3. **Eligibility & Cohort Policy Gate:** Inspects `user_profiles` (`is_adult` and `diabetes_care_status`) plus accepted assessment and privacy consents before running any ML assessment. Only `18+` adults with `diabetes_care_status == 'none'` (affirming no known diabetes and no known prediabetes) and required consents accepted may execute ML inference. Requests from `< 18` users, `'unsure'` users (encouraged to seek professional clinical clarification), known `'prediabetes'` users, or `'diagnosed_*'` users receive structured `403` rejections routing them to the appropriate educational/support pathway. *(This eligibility restriction does not establish clinical validity.)*
4. **ML Inference Service (`MLInferenceService`):** Verifies `MODEL_BUNDLE_DIR` SHA-256 digests (`model.joblib` SHA-256 `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`, `run_summary.json`, and anonymized `100`-row `shap_background_100.npz`) at startup. Fails closed (`503`) if missing or corrupted. Never loads raw `253,680`-row BRFSS CSVs at web runtime.
5. **AI Coach & Consent/Data Minimization:** Checks explicit `ai_coach_disclaimer` consent before invoking the configured cloud `LLMClient`. Prompts strip email, name, account IDs, IP addresses, and unnecessary medical/report identifiers, passing only categorical assessment tiers, operating-point flags, survey items, SHAP directional labels, the user question, and retrieved CDC/NIDDK/ADA snippets.

---

## 4. Key Sequence Diagrams

### 4.1 User Registration, Consent & Authentication Flow

```mermaid
sequenceDiagram
    actor U as User
    participant FE as React SPA
    participant API as Auth API (/api/v1/auth)
    participant DB as Database

    U->>FE: Enter email, password, 18+ attestation, care status & consents
    FE->>API: POST /auth/register (email, password, is_adult_attested, diabetes_care_status, consents)
    API->>API: Validate password strength + email uniqueness + hash (Argon2id)
    API->>DB: Transaction: insert users, user_profiles, user_consents, audit_events
    DB-->>API: User persisted (UUID)
    API-->>FE: 201 Created + Set-Cookie(HttpOnly refresh_token) + 15m access_token
    Note over FE,API: Refresh token (7d) stored as SHA-256 hash in auth_sessions & rotated on use
```

### 4.2 Adult Experimental Assessment & ML Inference Flow

```mermaid
sequenceDiagram
    actor U as Eligible Adult (18+, No Known Diabetes/Prediabetes)
    participant FE as Assessment Form
    participant API as Assessment Router
    participant Gate as Eligibility Gate
    participant ML as MLInferenceService
    participant DB as Database

    U->>FE: Submit 21 BRFSS survey inputs (with optional height/weight -> BMI helper)
    FE->>API: POST /assessments (inputs)
    API->>Gate: Verify is_adult=true & diabetes_care_status == 'none' & consents
    Gate-->>API: Eligible (or 403 if <18, unsure, known prediabetes, or diagnosed diabetes)
    API->>ML: predict_and_explain(validated_21_features)
    ML->>ML: Verify 21-feature schema -> frozen pipeline predict_proba -> apply tau_screen=0.16, tau_f1=0.23
    ML->>ML: Compute single-row interventional TreeExplainer SHAP (log-odds margin)
    ML-->>API: result_tier, operating_point_flags, shap_top_drivers, artifact_metadata
    API->>DB: Persist assessments + assessment_results + audit_events
    DB-->>API: Assessment ID
    API-->>FE: 201 Created (qualified categorical tier, SHAP drivers, non-reassurance & limitations notice)
```

### 4.3 Medical Report Upload & User Verification Flow (Secondary Extension, OCR Deferred)

```mermaid
sequenceDiagram
    actor U as User
    participant FE as Reports UI
    participant API as Reports API
    participant Store as Private File Storage
    participant BG as Background Extraction Adapter (OCR Deferred)
    participant DB as Database

    U->>FE: Select PDF/PNG/JPEG report (<= 10 MB)
    FE->>API: POST /medical-reports (multipart file + report_date)
    API->>API: Validate MIME + magic bytes + size limit
    API->>Store: Save with UUID object key (ignoring original filename on disk)
    API->>DB: Insert medical_reports (extraction_status="uploaded")
    API->>BG: Enqueue ReportExtractionAdapter task (report_id)
    API-->>FE: 202 Accepted (report_id, status="processing")
    BG->>Store: Read file bytes
    BG->>BG: Run ReportExtractionAdapter (MVP stub / deferred OCR -> empty or placeholder candidates)
    BG->>DB: Update status="awaiting_confirmation" (and insert extracted_report_values if any)
    U->>FE: Review/enter values against uploaded document preview
    FE->>API: POST /medical-reports/{id}/confirm (verified values)
    API->>DB: Mark extracted values confirmed & insert health_measurements(source="machine_extracted_verified")
    API-->>FE: 200 OK
```

### 4.4 AI Health Coach & RAG Safety Flow

```mermaid
sequenceDiagram
    actor U as User
    participant FE as Coach Chat UI
    participant API as Coach Endpoint
    participant Guard as Consent & Pre/Post Safety Filter
    participant RAG as Trusted KB Retriever
    participant DB as Database
    participant LLM as Configurable Cloud LLM (Ollama Future)

    U->>FE: Send message (optional assessment_id reference)
    FE->>API: POST /coach/conversations/{id}/messages
    API->>Guard: Verify ai_coach_disclaimer consent & scan prompt for acute emergency phrases
    alt Red-flag emergency keywords detected
        Guard-->>API: Deterministic urgent-care/emergency escalation banner
        API->>DB: Save message + emergency_triggered=true
        API-->>FE: Safe emergency escalation notice (bypasses normal LLM generation)
    else Standard preventive/educational query
        API->>DB: Verify assessment ownership & build minimized non-PII summary
        API->>RAG: Retrieve top-k curated CDC/NIDDK/ADA snippets
        API->>LLM: Prompt (safety instructions + retrieved chunks + minimized summary + question)
        LLM-->>API: Draft reply referencing retrieved source IDs
        API->>Guard: Verify zero diagnosis/prescribing/medication changes & attach citations + disclaimer
        API->>DB: Save coach_messages
        API-->>FE: 200 OK (grounded answer + citations + educational disclaimer)
    end
```

---

## 5. Logging, Monitoring & Fresh-Clone Bootstrap

- **Deployment Topologies:** Local development (`Vite :5173` + `Uvicorn :8000` + `SQLite` + console/file dev email sink) and containerized staging/production (`Docker Compose` with `nginx`, `uvicorn`, `PostgreSQL 16`, persistent volumes, and configurable `SMTP`).
- **Fresh-Clone Model Bundle Strategy (`U2`):** Because `.gitignore` excludes `artifacts/` and `data/`, large `.joblib` artifacts are never committed to Git. A documented `scripts/bootstrap_model_bundle.py` downloads/verifies a published model bundle (or validates locally regenerated Phase 1–3 artifacts) against exact SHA-256 checksums into `MODEL_BUNDLE_DIR`. At runtime:
  - If valid: `/health/live` (`200`) and `/health/ready` (`200`).
  - If missing or checksum-invalid: `/health/live` stays `200`, `/health/ready` returns `503` (`model_bundle_missing`), and `POST /assessments` fails closed with `503 MODEL_ARTIFACT_UNAVAILABLE`.
- **PII-Safe Structured Logs:** Global exception handlers normalize errors to `{error: {code, message, details, request_id}}`. JSON logs emit only `timestamp`, `request_id`, HTTP method/template, status, `latency_ms`, and opaque `user_id`—never logging passwords, reset tokens, survey health values, measurements, or coach messages.
