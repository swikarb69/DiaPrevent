# DiaPrevent — Database Architecture & Schema Design

**Document:** `docs/architecture/database_design.md`  
**Status:** Phase 4 — Product Architecture & Technical Design (Pre-Implementation, Review-Corrected)  
**Target Engine:** PostgreSQL `16` (staging/production) with SQLite `3` dev parity via SQLAlchemy `2.0` + Alembic

---

## 1. First-MVP Necessity Review & Normalization Decisions

To keep the initial MVP realistically sized while supporting clean phased growth, all **15** database tables are strictly partitioned between **Core First MVP (`10` tables, Alembic `001_mvp_core`)** and **Secondary Capstone Extensions (`5` tables, Alembic `002_secondary_tracking`)**.

- **Are all 15 tables needed in the first implementation?** **No.** Only the `10` Core MVP tables below are created and required for Milestones `M1`–`M5` (`Auth & Profile`, `Consent & Eligibility`, `Adult Assessment`, `ML Inference`, `Assessment History`, `Basic Dashboard`, `AI Coach`).
- **Streamlining Secondary Habit Storage:** Rather than maintaining a separate `16`th `habit_records` table alongside daily `lifestyle_logs`, daily habit toggles live cleanly inside `lifestyle_logs.habits_json`, yielding **15 normalized tables total (`10` MVP + `5` Secondary)**.

| Table | Alembic Stage | Necessity Decision & Justification |
|---|---|---|
| `users` | **MVP (`001`)** | **Required:** Isolates identity & Argon2id `password_hash` from health/demographic data. |
| `auth_sessions` | **MVP (`001`)** | **Required:** Stores SHA-256 hashes of rotating refresh tokens (`token_family_id`, `revoked_at`) for session security and logout. |
| `password_reset_tokens` | **MVP (`001`)** | **Required (`U4`):** Stores SHA-256 hashes of random `15`-min single-use reset tokens separately from active login sessions. |
| `user_profiles` | **MVP (`001`)** | **Required:** Enforces adult (`is_adult`) and `diabetes_care_status` eligibility gates and pathway routing. |
| `user_consents` | **MVP (`001`)** | **Required:** Immutable versioned consent log (`privacy_policy`, `research_ml_disclaimer`, `ai_coach_disclaimer`). |
| `assessments` | **MVP (`001`)** | **Required:** Immutable snapshot of submitted `21`-feature BRFSS inputs (`row` integrity preserved). |
| `assessment_results` | **MVP (`001`)** | **Required:** Stores model metadata (`artifact_sha256`, frozen operating points $\tau^*_{\text{screen}}/\tau^*_{\text{F1}}$, categorical `result_tier`, SHAP drivers) and internal `predicted_probability` decoupled from inputs. |
| `coach_conversations` | **MVP (`001`)** | **Required:** Tracks AI Health Coach threads, active `pathway_mode`, and optional `assessment_id` reference. |
| `coach_messages` | **MVP (`001`)** | **Required:** Stores turn history, retrieved source citations (`citations_json`), emergency flags, and safety filter flags. |
| `audit_events` | **MVP (`001`)** | **Required:** Append-only non-PHI security & deletion log (`SET NULL` on user deletion so compliance records survive purge without PII). |
| `medical_reports` | **Secondary (`002`)** | **Deferred to S1 (`U5`):** Metadata for uploaded PDF/image reports (`UUID` storage keys, MIME, SHA-256, extraction status). |
| `extracted_report_values` | **Secondary (`002`)** | **Deferred to S1 (`U5`):** Isolation firewall holding unconfirmed candidate markers until explicit user review/confirmation. |
| `health_measurements` | **Secondary (`002`)** | **Deferred to S1 (`U5`):** Verified personal readings (`HbA1c`, glucose, BP, BMI, lipids) tagged with strict `source_type` provenance. |
| `activity_logs` | **Secondary (`002`)** | **Deferred to S2:** Discrete physical activity records (`walking`, `running`, `cycling`, `football`, `other`) supporting multiple entries/day. |
| `lifestyle_logs` | **Secondary (`002`)** | **Deferred to S2:** One daily row per `(user_id, log_date)` storing sleep hours, sleep quality, optional daily `habits_json`, and notes. |

*(The vetted CDC/NIDDK/ADA RAG knowledge base is a read-only versioned static corpus bundled with the backend, not a mutable user database table.)*

---

## 2. Entity–Relationship Diagram

```mermaid
erDiagram
    users ||--|| user_profiles : "has profile"
    users ||--o{ auth_sessions : "owns sessions"
    users ||--o{ password_reset_tokens : "requests reset"
    users ||--o{ user_consents : "accepts/revokes"
    users ||--o{ assessments : "submits"
    assessments ||--o{ assessment_results : "evaluated by"
    users ||--o{ coach_conversations : "starts"
    assessments ||--o{ coach_conversations : "references (optional)"
    coach_conversations ||--o{ coach_messages : "contains"
    users ||--o{ audit_events : "triggers"
    users ||--o{ medical_reports : "uploads (S1)"
    medical_reports ||--o{ extracted_report_values : "stages candidates (S1)"
    users ||--o{ health_measurements : "tracks (S1)"
    extracted_report_values ||--o| health_measurements : "confirmed promotion (S1)"
    users ||--o{ activity_logs : "logs workouts (S2)"
    users ||--o{ lifestyle_logs : "logs sleep & habits (S2)"
```

---

## 3. Detailed Table Specifications

Cross-database compatibility: UUIDs use PostgreSQL `UUID` / SQLAlchemy `Uuid` (`CHAR(36)` in SQLite); JSON fields use `JSONB().with_variant(JSON(), "sqlite")`; timestamps are UTC (`TIMESTAMPTZ`).

### 3.1 `users` (MVP)
- **Columns:** `id` (`UUID`, PK), `email` (`VARCHAR(255)`, `NOT NULL`, `UNIQUE` normalized lowercase), `password_hash` (`VARCHAR(255)`, `NOT NULL` Argon2id PHC string), `is_active` (`BOOLEAN`, default `true`), `created_at` (`TIMESTAMPTZ`), `updated_at` (`TIMESTAMPTZ`).
- **Sensitive-Data Notes:** `password_hash` is excluded from all API response schemas.

### 3.2 `auth_sessions` (MVP)
- **Columns:** `id` (`UUID`, PK), `user_id` (`UUID`, FK $\to$ `users.id` `ON DELETE CASCADE`), `token_family_id` (`UUID`, `NOT NULL`), `refresh_token_hash` (`CHAR(64)`, `NOT NULL`, `UNIQUE`), `user_agent_summary` (`VARCHAR(255)`), `expires_at` (`TIMESTAMPTZ`, `NOT NULL`), `revoked_at` (`TIMESTAMPTZ`, nullable), `created_at` (`TIMESTAMPTZ`).
- **Indexes:** `(user_id, revoked_at)`, `token_family_id`.

### 3.3 `password_reset_tokens` (MVP)
- **Columns:** `id` (`UUID`, PK), `user_id` (`UUID`, FK $\to$ `users.id` `ON DELETE CASCADE`), `token_hash` (`CHAR(64)`, `NOT NULL`, `UNIQUE`), `expires_at` (`TIMESTAMPTZ`, `NOT NULL`), `used_at` (`TIMESTAMPTZ`, nullable), `created_at` (`TIMESTAMPTZ`).
- **Indexes:** `(user_id, used_at)`.

### 3.4 `user_profiles` (MVP)
- **Columns:** `user_id` (`UUID`, PK, FK $\to$ `users.id` `ON DELETE CASCADE`), `display_name` (`VARCHAR(100)`, nullable), `is_adult` (`BOOLEAN`, `NOT NULL`), `diabetes_care_status` (`VARCHAR(32)`, `NOT NULL` CHECK `IN ('none', 'unsure', 'prediabetes', 'diagnosed_type2', 'diagnosed_type1', 'diagnosed_gestational', 'diagnosed_other')`), `preferred_units` (`VARCHAR(16)`, default `'metric'`), `age_bracket_default` (`SMALLINT`, nullable CHECK `BETWEEN 1 AND 13`), `sex_default` (`SMALLINT`, nullable CHECK `IN (0, 1)`), `created_at` (`TIMESTAMPTZ`), `updated_at` (`TIMESTAMPTZ`).
- **Derived Eligibility Gate:** Adult experimental ML assessment is permitted **only** when `is_adult = true` AND `diabetes_care_status = 'none'` (affirming no known diabetes and no known prediabetes diagnosis) AND mandatory consents (`privacy_policy`, `research_ml_disclaimer`) are active. Users under `18`, users reporting `'unsure'` (routed to an educational pathway encouraging professional clarification), users reporting `'prediabetes'`, and users reporting any `'diagnosed_*'` subtype are blocked from ML endpoints (`403`) and routed to educational/support pathways. Restricting eligibility does **not** establish clinical validity.

### 3.5 `user_consents` (MVP)
- **Columns:** `id` (`UUID`, PK), `user_id` (`UUID`, FK $\to$ `users.id` `ON DELETE CASCADE`), `consent_type` (`VARCHAR(40)`, `NOT NULL` — `'privacy_policy'`, `'research_ml_disclaimer'`, `'ai_coach_disclaimer'`), `policy_version` (`VARCHAR(32)`, `NOT NULL`), `accepted` (`BOOLEAN`, `NOT NULL`), `recorded_at` (`TIMESTAMPTZ`, `NOT NULL`).
- **Indexes:** `(user_id, consent_type, recorded_at DESC)`.

### 3.6 `assessments` (MVP)
- **Columns:** `id` (`UUID`, PK), `user_id` (`UUID`, FK $\to$ `users.id` `ON DELETE CASCADE`), `experiment_id` (`VARCHAR(16)`, `NOT NULL`, default `'C'`), `inputs_json` (`JSON`, `NOT NULL` — exact `21`-feature BRFSS dictionary), `height_cm` (`NUMERIC(5,1)`, nullable), `weight_kg` (`NUMERIC(5,1)`, nullable), `bmi_used` (`SMALLINT`, `NOT NULL` CHECK `BETWEEN 10 AND 100`), `age_bracket` (`SMALLINT`, `NOT NULL` CHECK `BETWEEN 1 AND 13`), `gen_hlth` (`SMALLINT`, `NOT NULL` CHECK `BETWEEN 1 AND 5`), `created_at` (`TIMESTAMPTZ`, `NOT NULL`).
- **Indexes:** `(user_id, created_at DESC)`.

### 3.7 `assessment_results` (MVP)
- **Columns:** `id` (`UUID`, PK), `assessment_id` (`UUID`, FK $\to$ `assessments.id` `ON DELETE CASCADE`), `user_id` (`UUID`, FK $\to$ `users.id` `ON DELETE CASCADE`), `model_family` (`VARCHAR(32)`, `NOT NULL`), `config_id` (`VARCHAR(64)`, `NOT NULL`), `artifact_sha256` (`CHAR(64)`, `NOT NULL`), `protocol_version` (`VARCHAR(32)`, `NOT NULL`), `predicted_probability` (`DOUBLE PRECISION`, `NOT NULL` CHECK `BETWEEN 0.0 AND 1.0` — retained internally for audit/operating-point reproducibility, **not** surfaced as a personal diabetes-risk % in default UI), `tau_screen` (`NUMERIC(4,2)`, `NOT NULL`), `tau_f1` (`NUMERIC(4,2)`, `NOT NULL`), `meets_screening_operating_point` (`BOOLEAN`, `NOT NULL`), `meets_f1_operating_point` (`BOOLEAN`, `NOT NULL`), `result_tier` (`VARCHAR(40)`, `NOT NULL` CHECK `IN ('below_research_operating_points', 'research_screening_band', 'research_balanced_band')`), `limitations_note` (`TEXT`, `NOT NULL`), `shap_base_value` (`DOUBLE PRECISION`, nullable), `shap_output_scale` (`VARCHAR(32)`, nullable), `shap_contributions_json` (`JSON`, nullable), `created_at` (`TIMESTAMPTZ`, `NOT NULL`).
- **Constraints & Indexes:** `UNIQUE(assessment_id, model_family, config_id)`; Index `(user_id, created_at DESC)`.

### 3.8 `coach_conversations` & `coach_messages` (MVP)
- **`coach_conversations`:** `id` (`UUID`, PK), `user_id` (`UUID`, FK $\to$ `users.id` `ON DELETE CASCADE`), `assessment_id` (`UUID`, FK $\to$ `assessments.id` `ON DELETE SET NULL`, nullable), `pathway_mode` (`VARCHAR(32)`, `NOT NULL`), `title` (`VARCHAR(140)`), `created_at` (`TIMESTAMPTZ`), `updated_at` (`TIMESTAMPTZ`). Index `(user_id, updated_at DESC)`.
- **`coach_messages`:** `id` (`UUID`, PK), `conversation_id` (`UUID`, FK $\to$ `coach_conversations.id` `ON DELETE CASCADE`), `role` (`VARCHAR(24)`, `NOT NULL` CHECK `IN ('user', 'assistant', 'system_notice')`), `content` (`TEXT`, `NOT NULL`), `citations_json` (`JSON`, nullable), `emergency_triggered` (`BOOLEAN`, default `false`), `guardrail_flags_json` (`JSON`, nullable), `created_at` (`TIMESTAMPTZ`). Index `(conversation_id, created_at ASC)`.

### 3.9 `audit_events` (MVP)
- **Columns:** `id` (`UUID`, PK), `user_id` (`UUID`, FK $\to$ `users.id` `ON DELETE SET NULL`, nullable), `event_type` (`VARCHAR(64)`, `NOT NULL`), `resource_type` (`VARCHAR(40)`, nullable), `resource_id` (`VARCHAR(64)`, nullable), `ip_hash` (`CHAR(64)`, nullable), `status` (`VARCHAR(24)`, `NOT NULL`), `metadata_json` (`JSON`, nullable — strictly zero PII/PHI/secrets), `created_at` (`TIMESTAMPTZ`, `NOT NULL`).
- **Indexes:** `(user_id, created_at DESC)`, `(event_type, created_at DESC)`.

### 3.10 Secondary Extension Tables (`002_secondary_tracking`, Deferred After MVP)
- **`medical_reports` (S1):** `id` (`UUID`, PK), `user_id` (`UUID`, FK `CASCADE`), `storage_key` (`VARCHAR(128)`, `UNIQUE`), `original_filename_sanitized` (`VARCHAR(255)`), `mime_type` (`VARCHAR(64)`), `byte_size` (`INTEGER` CHECK `> 0 AND <= 10485760`), `file_sha256` (`CHAR(64)`), `report_date` (`DATE`, nullable), `extraction_status` (`VARCHAR(32)` CHECK `IN ('uploaded', 'processing', 'awaiting_confirmation', 'confirmed', 'failed')`), `created_at`, `updated_at`.
- **`extracted_report_values` (S1):** `id` (`UUID`, PK), `report_id` (`UUID`, FK `CASCADE`), `user_id` (`UUID`, FK `CASCADE`), `measurement_type` (`VARCHAR(40)`), `extracted_value_raw` (`VARCHAR(64)`), `proposed_numeric_value` (`NUMERIC(10,3)`, nullable), `proposed_unit` (`VARCHAR(24)`, nullable), `confidence_score` (`NUMERIC(4,3)`, nullable), `review_status` (`VARCHAR(32)` CHECK `IN ('pending', 'confirmed', 'edited_and_confirmed', 'rejected')`, default `'pending'`), `reviewed_at` (`TIMESTAMPTZ`, nullable).
- **`health_measurements` (S1):** `id` (`UUID`, PK), `user_id` (`UUID`, FK `CASCADE`), `measurement_type` (`VARCHAR(40)`), `value_numeric` (`NUMERIC(10,3)`), `unit` (`VARCHAR(24)`), `measured_at` (`TIMESTAMPTZ`), `source_type` (`VARCHAR(32)` CHECK `IN ('user_entered', 'machine_extracted_verified', 'clinician_verified')`), `source_report_value_id` (`UUID`, FK $\to$ `extracted_report_values.id` `ON DELETE SET NULL`, nullable), `notes` (`VARCHAR(500)`, nullable), `created_at` (`TIMESTAMPTZ`). Index `(user_id, measurement_type, measured_at DESC)`.
- **`activity_logs` (S2):** `id` (`UUID`, PK), `user_id` (`UUID`, FK `CASCADE`), `activity_type` (`VARCHAR(32)`), `duration_minutes` (`SMALLINT` CHECK `BETWEEN 1 AND 1440`), `intensity` (`VARCHAR(16)` CHECK `IN ('light', 'moderate', 'vigorous')`), `logged_at` (`TIMESTAMPTZ`), `notes` (`VARCHAR(300)`). Index `(user_id, logged_at DESC)`.
- **`lifestyle_logs` (S2):** `id` (`UUID`, PK), `user_id` (`UUID`, FK `CASCADE`), `log_date` (`DATE`), `sleep_hours` (`NUMERIC(4,2)` CHECK `BETWEEN 0 AND 24`), `sleep_quality` (`SMALLINT` CHECK `BETWEEN 1 AND 5`), `habits_json` (`JSON`, nullable — e.g. `{"daily_fruits": true, "daily_veggies": true, "active_30m": false}`), `notes` (`VARCHAR(300)`). Constraint `UNIQUE(user_id, log_date)`.
