# DiaPrevent — Product Requirements Specification

**Document:** `docs/architecture/product_requirements.md`  
**Status:** Phase 4 — Product Architecture & Technical Design (Pre-Implementation, Review-Corrected)  
**Research Baseline:** Phases 1–3 (`c7a5a67`), grounded in [phase3_final_experimental_report.md](../../reports/phase3_final_experimental_report.md)

---

## 1. Product Vision

**DiaPrevent** is a research-grounded preventive health education, lifestyle tracking, and experimental diabetes-status assessment platform built as a university engineering capstone on top of the completed Phase 1–3 CDC Behavioral Risk Factor Surveillance System (BRFSS) machine learning research.

The platform helps eligible adults explore modifiable lifestyle habits, review qualified categorical experimental model outputs with transparent local SHAP explanations, organize personal health records, and engage with an evidence-grounded AI Health Coach to prepare informed questions for healthcare professionals.

> **Mandatory Clinical & Scientific Guardrail:**  
> DiaPrevent is an **educational and research-grounded preventive awareness platform**, **not** a Software as a Medical Device (SaMD), clinical risk tool, or diagnostic system. Its ML component evaluates a cross-sectional U.S. adult survey dataset (`Diabetes_binary = 1` combines prediabetes and diabetes) and **does not predict future diabetes onset**, **does not diagnose diabetes**, **does not assess Type 1 diabetes**, and **must never be applied to children or adolescents (`< 18` years) or to adults with known prediabetes or diagnosed diabetes**. Restricting platform eligibility to adults without a known diabetes or prediabetes diagnosis aligns usage with the intended screening research boundary and **does not** make the model clinically validated.

---

## 2. Target Users & Eligibility Pathways

DiaPrevent routes authenticated users into explicit pathways based on self-declared age cohort and care status during onboarding (stored in `user_profiles`):

| User Persona | Cohort / Eligibility Gate | Permitted Platform Capabilities | Prohibited / Disabled Capabilities |
|---|---|---|---|
| **1. Eligible Adult (`18+`, Affirmed No Known Diabetes or Prediabetes)** | `is_adult = true` AND `diabetes_care_status == 'none'` (affirms no known diabetes and no known prediabetes) AND required consents accepted | **Core MVP:** experimental 21-item categorical status assessment, local SHAP factor directions, assessment history, basic dashboard, AI Health Coach. **Secondary extension:** manual health measurements, report upload (`ReportExtractionAdapter` stub; OCR deferred), basic activity/sleep tracking | **Never** displays personal diabetes-risk percentages, clinical risk scores, diagnostic labels, future-onset claims, or treatment instructions |
| **2. Adult With Unconfirmed Status (`'unsure'`)** | `is_adult = true` AND `diabetes_care_status == 'unsure'` | **Status clarification & educational pathway** (`status_clarification_educational`): general preventive health education, AI Coach educational Q&A, and clear prompt encouraging professional clinical clarification (e.g., HbA1c/FPG discussion with a clinician) | **ML experimental assessment strictly disabled (`HTTP 403`)**; `'unsure'` users do **not** automatically qualify for assessment until confirming they have no known prediabetes/diabetes |
| **3. Adult With Known Prediabetes or Diagnosed Diabetes (`18+`)** | `is_adult = true` AND `diabetes_care_status IN ('prediabetes', 'diagnosed_type2', 'diagnosed_type1', 'diagnosed_gestational', 'diagnosed_other')` | Dedicated **educational & lifestyle-support pathway**: preventive habit/activity tracking, nutrition & exercise education, clinician question preparation, basic measurement & report archive | **ML assessment strictly disabled (`HTTP 403`)**; never used to monitor prediabetes/diabetes progression, prognosis, or treatment effectiveness; never suggests medication changes |
| **4. Guardian / Parent Exploring Pediatric Wellness** | `is_adult = true` viewing general youth wellness content | Age-appropriate general nutrition, sleep, and physical activity education with guardian guidance | **Pediatric ML assessment strictly disabled (`HTTP 403`)**; adult BRFSS model never executes for `< 18` subjects |
| **5. Child / Adolescent Self-Signup (`< 18`)** | `is_adult = false` | Account ML assessment blocked; directed to age-appropriate educational notice and guardian-supported guidance | All adult ML assessments, unguarded AI coaching, and clinical report uploads |

---

## 3. Core User Journeys

### Journey 1 — Registration, Consent & Eligibility Routing (Core MVP)
1. User registers with email + strong password (`>= 12` chars), attests adult status (`18+`), declares `diabetes_care_status`, and records informed consents (`privacy_policy`, `research_ml_disclaimer`, plus dedicated `ai_coach_disclaimer` prior to coach use).
2. Users under `18` are blocked from experimental ML assessments; users reporting `'unsure'` are routed to the Status Clarification Educational Pathway encouraging professional clinical clarification without running the ML model; and users reporting `'prediabetes'` or any `'diagnosed_*'` subtype are routed to the Educational & Lifestyle-Support Pathway with an explanation of why the UCI ID `891` status classifier is inappropriate for known prediabetes/diabetes.

### Journey 2 — Adult Experimental Diabetes-Status Assessment (Core MVP)
1. Eligible adult (`is_adult = true`, `diabetes_care_status == 'none'`, affirming no known diabetes or prediabetes diagnosis and having accepted all required assessment and privacy consents) completes a structured `21`-item health and lifestyle survey matching exact BRFSS coding (`Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`, `HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, height/weight-derived or direct `BMI`, `Age` `1–13`, `Sex`, `Education`, `Income`).
2. Backend validates domain bounds strictly (`422` on missing or out-of-range inputs), enforces adult non-diagnosed eligibility (`403` otherwise), invokes the verified `XGBoost Primary C` pipeline (`xgb_d5_lr0.05_unweighted`), applies frozen Phase 3 research operating points ($\tau^*_{\text{screen}} = 0.16$, $\tau^*_{\text{F1}} = 0.23$), computes single-row local SHAP factor directions, and saves an immutable assessment record.
3. UI displays the exact persisted **`research_model_output`** (`0–1` scale) alongside the **qualified categorical experimental model result** (`Below Research Screening Operating Point`, `Meets Research Screening Operating Point`, or `Meets Research Screening & Balanced Operating Points`)—explicitly framed as the model's estimated probability of the combined self-reported diabetes/prediabetes label in its research dataset, never as a percentage chance of developing diabetes, clinical diagnosis, or future-onset forecast—together with:
   - Explanation that the training dataset's positive class (`Diabetes_binary = 1`) combines **prediabetes and diabetes** (`13.93%` prevalence in UCI ID `891`).
   - Explicit limitation context (`PPV ≈ 32.4%` at $\tau^*_{\text{screen}}$ on Phase 3 held-out data; model is cross-sectional and not clinically validated).
   - **Non-reassurance warning** when below $\tau^*_{\text{screen}}$: lower experimental output does **not** rule out diabetes or prediabetes (e.g., `25.0%` of positive test records scored below $\tau^*_{\text{screen}} = 0.16$ in Phase 3) and never replaces HbA1c or fasting plasma glucose testing.

### Journey 3 — AI Health Coach Conversation (Core MVP)
1. User opens the AI Health Coach (optionally referencing a saved assessment ID after accepting `ai_coach_disclaimer`).
2. Backend retrieves vetted educational snippets (CDC, NIDDK, ADA public guidelines) plus minimized non-PII facts from the user's saved assessment (categorical tier, operating-point flags, survey items, and SHAP labels—omitting email, name, account IDs, IP address, and unnecessary clinical/report identifiers). The LLM never computes, modifies, or overrides model outputs.
3. Coach explains survey concepts, offers general preventive habit suggestions, helps prepare clinician questions, attaches retrieved source citations, and triggers deterministic emergency escalation notices when acute red-flag symptoms appear.

### Journey 4 — Manual Measurements & Report Upload Workflow (Secondary Capstone Extension)
1. User manually records home/lab readings (`HbA1c`, `Fasting Glucose`, `Systolic/Diastolic BP`, `Weight`, `BMI`, lipids) tagged `source_type = "user_entered"`.
2. User uploads a PDF/PNG/JPEG lab report (`<= 10 MB`). Backend validates MIME + magic bytes, stores the file privately under a UUID key, invokes a stubbed/abstract `ReportExtractionAdapter` asynchronously (**actual OCR implementation deferred**), and stores any future/mocked candidate rows in `extracted_report_values` (`pending`).
3. No machine-extracted candidate enters `health_measurements` until the user explicitly reviews, edits if needed, and confirms (`source_type = "machine_extracted_verified"`).

### Journey 5 — Basic Activity & Lifestyle Logging (Secondary Capstone Extension)
1. User logs basic activities (`walking`, `running`, `cycling`, `football`, `other`), duration, sleep hours, and daily habits in `lifestyle_logs`.
2. Dashboard renders simple consistency summaries without claiming causal risk reduction.

---

## 4. Functional Requirements

| ID | Domain | Requirement Summary | Tier |
|---|---|---|---|
| **FR-AUTH-1** | Auth | Email/password registration, Argon2id hashing, login, logout, refresh-token rotation, and SHA-256 hashed single-use password reset flow (dev sink + configurable SMTP). | **MVP** |
| **FR-AUTH-2** | Consent & Eligibility | Enforce `18+` adult attestation, strict `diabetes_care_status == 'none'` gating for ML (excluding `'unsure'`, `'prediabetes'`, `'diagnosed_*'`, and `< 18`), and versioned consent tracking (`privacy_policy`, `research_ml_disclaimer`, `ai_coach_disclaimer`). | **MVP** |
| **FR-AUTH-3** | Privacy | JSON personal-data export and full cascading account deletion (`users`, health records, storage objects + anonymized audit event). | **MVP** |
| **FR-PROF-1** | Profile | Manage demographics, `diabetes_care_status`, and pathway routing (`adult_assessment` vs. `status_clarification_educational` vs. `prediabetes_support` vs. `diagnosed_support` vs. `pediatric_blocked`). | **MVP** |
| **FR-ASSESS-1** | Assessment & ML | Validate `21` exact UCI ID `891` features on server (`0` client-side scoring), persist inputs, model SHA-256, frozen research operating points ($\tau^*_{\text{screen}} = 0.16$, $\tau^*_{\text{F1}} = 0.23$), categorical result tier, and local SHAP attributions. | **MVP** |
| **FR-ASSESS-2** | History | View saved assessment history over time with clear warning that shifts reflect changed survey answers rather than disease progression or causal risk changes. | **MVP** |
| **FR-DASH-1** | Dashboard | Basic dashboard displaying latest qualified categorical result, assessment history timeline, non-reassurance & limitations card, and AI Coach entry point. | **MVP** |
| **FR-COACH-1** | AI Coach | Configurable cloud `LLMClient` abstraction (Ollama optional future provider) grounded in curated CDC/NIDDK/ADA RAG corpus with citations, consent, and minimized data. | **MVP** |
| **FR-COACH-2** | AI Safety | Deterministic pre/post safety filter blocking diagnosis, prescribing, medication titration advice, and triggering emergency guidance on red-flag phrases. | **MVP** |
| **FR-MEAS-1** | Health Info | Manual CRUD for clinical/home readings tracking explicit provenance (`user_entered`, `machine_extracted_verified`, `clinician_verified`). | **Secondary** |
| **FR-REP-1** | Reports | Secure PDF/PNG/JPEG upload, magic-byte validation, private UUID storage, abstract `ReportExtractionAdapter` (actual OCR deferred), and mandatory human confirmation workflow. | **Secondary** |
| **FR-LIFE-1** | Lifestyle | Basic activity logs, daily sleep hours, and simple habit completion logs without punitive scoring or causal claims. | **Secondary** |

---

## 5. Non-Functional Requirements

| Category | Target / Specification |
|---|---|
| **Security & Privacy** | Argon2id password hashing (`memory_cost >= 64 MiB`), strict owner-scoped authorization (`user_id == current_user.id`), TLS 1.2+/HTTPS in deployment, zero secrets in Git, and **zero PII/PHI in application logs**. |
| **ML Integrity & Reproducibility** | Server-only inference via frozen SHA-256-verified `.joblib` pipeline (`XGBoost Primary C`); missing or invalid artifacts fail closed (`503`) rather than training or returning fallback scores. |
| **Performance & Latency** | CRUD & Dashboard APIs `< 250 ms` p95; Single-row XGBoost inference + local SHAP `< 150 ms` p95; AI Coach response `< 5 s` p95; Report upload `< 1 s`. |
| **Reliability & Observability** | Structured JSON logs with `request_id` correlation (no PII/PHI), Alembic migrations (`001_mvp_core` vs. `002_secondary_tracking`), `pytest` + `Vitest` test suites. |
| **Accessibility & UX** | WCAG 2.1 AA form labels, keyboard navigation, plain-language tooltips for BRFSS questions (`Age` brackets, `GenHlth` 1–5 scale, BMI helper), and responsive layout. |

---

## 6. MVP vs. Secondary vs. Future Scope

| Tier | Scope Items | Justification |
|---|---|---|
| **Core First MVP (`M1`–`M5`)** | 1. Auth & User Profile (`FR-AUTH-1`, `FR-AUTH-3`, `FR-PROF-1`)<br/>2. Consent & Eligibility Enforcement (`FR-AUTH-2`)<br/>3. Adult Experimental Assessment (`FR-ASSESS-1`)<br/>4. Backend Model Inference + Local SHAP (`FR-ASSESS-1`)<br/>5. Assessment History (`FR-ASSESS-2`)<br/>6. Basic Dashboard (`FR-DASH-1`)<br/>7. Educational AI Coach with Safety Boundaries (`FR-COACH-1..2`) | Achievable 2-credit capstone core backed by `10` normalized database tables, delivering an end-to-end, scientifically guarded platform without peripheral engineering bloat. |
| **Secondary Capstone Extension (`S1`–`S2`)** | Manual Health Measurements (`FR-MEAS-1`), Secure Report Upload + `ReportExtractionAdapter` stub (`OCR` deferred) + Human Confirmation UI (`FR-REP-1`), Basic Activity & Sleep Logging (`FR-LIFE-1`) | Implemented via `5` modular secondary tables after Core MVP stabilizes; keeps report upload/confirmation architecture realistic while deferring real OCR implementation. |
| **Future Backlog (Out of Capstone Scope)** | Production/advanced medical OCR & VLM table parsing, food image recognition, advanced nutrition logging, Apple/Garmin/Fitbit wearable integrations, advanced activity integrations, pediatric-specific clinical research & modeling (`< 18`), local self-hosted `Ollama` LLM backend option, multilingual support | Explicitly fenced outside MVP and initial capstone build to protect schedule realism, scientific validity, and regulatory boundaries. |
