# DiaPrevent — Implementation Roadmap, Scope & Resolved Decisions

**Document:** `docs/architecture/implementation_roadmap.md`  
**Status:** Phase 4 — Product Architecture & Technical Design (Pre-Implementation, Review-Corrected)

---

## 1. Phased Implementation Plan

### Part I — Achievable Core First MVP (`M1`–`M5`, `10` DB Tables via Alembic `001_mvp_core`)

Focused strictly on the **7 prioritized MVP capabilities** (`Auth & Profile`, `Consent & Eligibility`, `Adult Experimental Assessment`, `Backend ML Inference`, `Assessment History`, `Basic Dashboard`, and `AI Coach with Safety Boundaries`):

| Milestone | Scope & Deliverables | Dependencies | Acceptance Criteria |
|---|---|---|---|
| **M1: Backend Core & MVP Schema** | FastAPI skeleton, `BaseSettings` `.env` config, Alembic migration `001_mvp_core` (`10` tables: `users`, `auth_sessions`, `password_reset_tokens`, `user_profiles`, `user_consents`, `assessments`, `assessment_results`, `coach_conversations`, `coach_messages`, `audit_events`), Docker Compose (`api`, `db`). | Approved Phase 4 architecture | `alembic upgrade head` succeeds on PostgreSQL `16` and dev SQLite; `/health/live` returns `200`; zero PII/PHI in structured logs. |
| **M2: Auth, Consent & Eligibility Gate** | Register (`Argon2id`), login, refresh-token rotation + family reuse revocation, logout, `256`-bit hashed reset tokens (`U4`: dev console/file sink + configurable SMTP), profile & versioned consents, JSON export, account purge, strict `18+` and `diabetes_care_status == 'none'` gate. | **M1** | Cross-user BOLA tests fail closed (`403`/`404`); `< 18`, `'unsure'`, `'prediabetes'`, and `'diagnosed_*'` users get `403` on ML routes; account deletion wipes health records + preserves anonymized audit row. |
| **M3: `MLInferenceService`, Assessment API & History** | `scripts/bootstrap_model_bundle.py` (`U2`), SHA-256 verification + fail-closed `503`, `21`-feature validation, `XGBoost Primary C` inference, frozen research operating points ($\tau^*_{\text{screen}} = 0.16$, $\tau^*_{\text{F1}} = 0.23$), qualified categorical `result_tier` (`U3`), single-row interventional `TreeExplainer` SHAP, `POST/GET /assessments`. | **M1**, **M2**, Phase 3 artifacts | Runtime probabilities match offline `XGBoost Primary C` test fixtures within `< 1e-6`; single-row SHAP additivity `< 1e-4`; missing/invalid `.joblib` fails closed (`503`). |
| **M4: Retrieval-Grounded AI Health Coach** | Static curated CDC/NIDDK/ADA knowledge corpus, local hybrid retriever, configurable cloud `LLMClient` adapter (`U1`: consent-gated, minimized non-PII prompts; Ollama optional future provider), pre-LLM emergency detector, post-LLM diagnosis/medication blocker & citation check. | **M2**, **M3** | Acute emergency phrases trigger urgent-care notice without calling LLM; LLM cannot alter saved predictions; answers enforce retrieved citations & disclaimer. |
| **M5: Frontend Core MVP (`React + TS + Vite + Tailwind`)** | Registration/login + eligibility/consent UI (separate pathways for `< 18`, `'unsure'` status clarification, known `'prediabetes'`, and `'diagnosed_*'`), `21`-item BRFSS assessment wizard (with BMI calculator), categorical experimental result + non-reassurance warning + SHAP factor view (`U3`), assessment history, basic dashboard, AI Coach panel, export/delete UI. | **M2**, **M3**, **M4** | End-to-end flows pass smoke tests cleanly without exposing personal diabetes-risk percentages, `"survey similarity"` wording, or clinical diagnostic claims. |

### Part II — Secondary Capstone Extensions (`S1`–`S2`, `5` DB Tables via Alembic `002_secondary_tracking`)

Implemented only after Part I (`M1`–`M5`) passes end-to-end acceptance checks:

| Milestone | Scope & Deliverables | Dependencies | Acceptance Criteria |
|---|---|---|---|
| **S1: Manual Measurements & Report Upload (`U5`)** | `health_measurements` (`user_entered` provenance), `StorageBackend` private UUID storage, `medical_reports` upload (`<= 10 MB`, magic-byte check), abstract `ReportExtractionAdapter` (**actual OCR implementation deferred**), and `extracted_report_values` review UI promoting explicitly confirmed values as `machine_extracted_verified`. | **M5** | Spoofed/oversized files rejected (`413`/`415`/`422`); unconfirmed candidates never pollute `health_measurements`; manual entries clearly labeled `user_entered`. |
| **S2: Basic Activity & Sleep Logs** | `activity_logs` and `lifestyle_logs` (sleep hours/quality + optional `habits_json`), simple non-punitive consistency summary on Dashboard without causal risk claims. | **S1** | Activity/sleep CRUD works with strict owner scoping; dashboard stays descriptive and free of clinical risk claims. |

### Part III — Future Backlog (Explicitly Outside Initial MVP & Capstone Scope)

- **Actual/advanced medical OCR** (`Tesseract`, cloud Document AI, or VLM lab-table parsing) plugged into `ReportExtractionAdapter`.
- Food image recognition and detailed macro/micronutrient nutrition tracking.
- Wearable & fitness-platform integrations (Apple Health, Garmin, Fitbit, Google Fit) and advanced activity telemetry.
- **Pediatric-specific ML research & modeling (`< 18`)** (strictly gated on dedicated pediatric clinical datasets and ethics review).
- Optional self-hosted `Ollama` `LLMClient` deployment profile, guardian sub-accounts, and multilingual translation.

---

## 2. Testing & Verification Strategy

1. **Unit Tests (`pytest` + `Vitest`):**
   - Backend: Argon2id hashing, rotating refresh tokens & reuse revocation, single-use hashed password reset tokens (`U4`), Pydantic `21`-feature BRFSS bounds, pre/post AI safety filters, and magic-byte validator (`S1`).
   - Frontend: Survey validation, unit conversion $\to$ rounded `BMI`, eligibility warning banners (`< 18`, `'unsure'`, `'prediabetes'`, `'diagnosed_*'`), and categorical non-reassurance rendering (`U3`).
2. **ML Contract & Regression Tests (`pytest`):**
   - Verify `MLInferenceService` matches saved `XGBoost Primary C` test probabilities within `< 1e-6` regardless of incoming JSON key order, enforces SHA-256 verification, verifies single-row SHAP additivity `< 1e-4`, and fails closed (`503`) when `MODEL_BUNDLE_DIR` lacks verified artifacts.
   - Keep all existing Phase 2 & Phase 3 verification tests (`56` passing tests) untouched and green.
3. **API Integration & Security Tests (`FastAPI TestClient` / `httpx`):**
   - Verify BOLA/IDOR isolation across users, `403` eligibility blocks (`< 18`, `'unsure'`, `'prediabetes'`, `'diagnosed_*'`), `ai_coach_disclaimer` consent enforcement, and account deletion cascade + anonymized `audit_events`.
4. **End-to-End Smoke Tests (`Playwright`):**
   - Register eligible adult $\to$ submit `21`-item assessment $\to$ inspect qualified categorical result tier, combined-class limitations, non-reassurance notice & SHAP drivers $\to$ consult AI Health Coach $\to$ export JSON / delete account.

---

## 3. Resolved Architecture Decisions (`U1`–`U5`)

All five open design items from the initial draft are now resolved as binding architecture baselines:

| # | Decision Area | Approved Resolution |
|---|---|---|
| **U1** | **AI Coach LLM Provider** | Implement a configurable `LLMClient` provider abstraction using an initial configurable cloud provider that enforces explicit `ai_coach_disclaimer` user consent, minimizes transmitted personal data, and omits unnecessary medical/account identifiers; retain `Ollama` as an optional future provider. |
| **U2** | **Model Bundle Distribution** | Never commit large `.joblib` model artifacts; provide `scripts/bootstrap_model_bundle.py` (release download or documented reproducible local Phase 1–3 build) with SHA-256 verification, and fail closed (`503`) if missing or invalid. |
| **U3** | **Assessment Result Framing** | Expose exact persisted `research_model_output` (`0–1` dataset classification probability) alongside qualified categorical experimental tiers anchored to frozen Phase 3 research operating points ($\tau^*_{\text{screen}} = 0.16$, $\tau^*_{\text{F1}} = 0.23$), with explicit statement that it is not a clinical diagnosis, validated personal risk estimate, percentage chance of developing diabetes, or future-onset prediction (nor an unvalidated `"survey similarity"` score), plus non-reassurance guidance for lower outputs. |
| **U4** | **Password Reset Email Transport** | Support a local development email sink (`ENV=local`) and configurable production `SMTP`; issue random `256`-bit, short-lived (`15 min`), single-use reset tokens stored strictly as SHA-256 hashes. |
| **U5** | **Measurements & Report OCR Scope** | Include manual measurement entry and secure report upload in the capstone architecture (`Secondary S1`) behind an abstract `ReportExtractionAdapter`, **deferring actual OCR implementation**, and requiring explicit user confirmation before any extracted candidate enters verified `health_measurements`. |
