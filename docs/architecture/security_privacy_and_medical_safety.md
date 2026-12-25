# DiaPrevent — Security, Privacy & Medical Safety Architecture

**Document:** `docs/architecture/security_privacy_and_medical_safety.md`  
**Status:** Phase 4 — Product Architecture & Technical Design (Pre-Implementation, Review-Corrected)

---

## 1. Authentication & Session Lifecycle

1. **Password Hashing:** `Argon2id` (`argon2-cffi` / `pwdlib`), minimum `memory_cost = 65536 KiB (64 MiB)`, `time_cost = 3`, `parallelism = 2`, cryptographic per-user salt, stored strictly as PHC strings in `users.password_hash`. Enforce `12..128` char bounds to reject weak inputs and prevent hash DoS.
2. **Access & Refresh Token Lifecycle:**
   - **Access Token:** Short-lived signed JWT (`15 min` TTL, containing `sub=user_id`, `jti`, `iat`, `exp`—never email, health flags, or clinical metadata). Sent via `Authorization: Bearer`.
   - **Refresh Token:** `256`-bit random opaque secret issued in `HttpOnly; Secure; SameSite=Lax; Path=/api/v1/auth` cookie (`7 day` TTL), stored exclusively as a **SHA-256 hex digest** in `auth_sessions`.
   - **Rotation & Reuse Detection:** Every `/auth/refresh` revokes the presented token (`revoked_at`) and issues a replacement in the same `token_family_id`. Presenting a previously revoked token immediately revokes the entire `token_family_id`.
3. **Password Reset (`U4`):**
   - **Tokens:** `256`-bit CSPRNG random single-use token, `15 min` TTL, stored solely as a **SHA-256 hex digest** in `password_reset_tokens` (`used_at` marked atomically on confirm).
   - **Transport:** Development-only local email sink (`ENV=local`) and configurable production `SMTP` via `.env`. `/password-reset/request` always returns `202 Accepted` to prevent email enumeration, and confirming a reset revokes all active `auth_sessions` for that user.

---

## 2. Authorization, Eligibility Gate & Cross-User Isolation

- **Strict Assessment Eligibility Gate:** Dependency guard checks `user_profiles.is_adult`, `user_profiles.diabetes_care_status`, and accepted consents before running any ML endpoint:
  - **Blocked `< 18` (`403 PEDIATRIC_ASSESSMENT_BLOCKED`):** `is_adult = false`.
  - **Blocked Unconfirmed Status (`403 CARE_STATUS_CLARIFICATION_REQUIRED`):** `diabetes_care_status == 'unsure'` $\to$ `status_clarification_educational` pathway encouraging professional clarification (`'unsure'` users never qualify automatically for ML assessment).
  - **Blocked Known Prediabetes (`403 KNOWN_PREDIABETES_PATHWAY`):** `diabetes_care_status == 'prediabetes'` $\to$ educational & lifestyle-support pathway.
  - **Blocked Diagnosed Diabetes (`403 DIAGNOSED_USER_PATHWAY`):** `diabetes_care_status IN ('diagnosed_type2', 'diagnosed_type1', 'diagnosed_gestational', 'diagnosed_other')` $\to$ educational & lifestyle-support pathway.
  - **Permitted Only:** `is_adult = true` AND `diabetes_care_status == 'none'` (user explicitly affirms no known diabetes and no known prediabetes diagnosis) AND active `privacy_policy` + `research_ml_disclaimer` consents. *(This eligibility restriction aligns usage with the research screening boundary and does **not** establish clinical validity.)*
- **Strict Ownership Enforcement (Anti-BOLA/IDOR):** Every repository query on `assessments`, `assessment_results`, `coach_conversations`, `medical_reports`, `extracted_report_values`, `health_measurements`, `activity_logs`, and `lifestyle_logs` requires `WHERE id = :resource_id AND user_id = :current_user_id`. No user-supplied `user_id` is accepted in payloads.
- **Unauthenticated Surface:** Restricted solely to `/health/live`, `/health/ready`, `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/password-reset/*`, and public educational pages.

---

## 3. Infrastructure, Transport, Injection & Upload Security

| Control Area | Architecture Specification |
|---|---|
| **Transport (HTTPS)** | TLS `1.2+` enforced at reverse proxy (`nginx` / PaaS ingress) with HSTS (`max-age=31536000; includeSubDomains`) in staging/production; `Secure` cookie flag enforced outside local HTTP dev. |
| **Secret Management** | Managed strictly via `.env` / environment variables loaded by Pydantic `BaseSettings` (`JWT_SIGNING_KEY`, `DATABASE_URL`, `LLM_API_KEY`, `SMTP_*`); zero secrets in Git. |
| **Input & SQL Injection** | Strict Pydantic v2 schemas (`extra="forbid"`, exact BRFSS domain bounds) + parameterized SQLAlchemy 2.0 ORM queries; zero string-formatted SQL. |
| **XSS & CSRF** | React escapes rendered text; access tokens travel in `Authorization: Bearer` headers (immune to ambient cookie CSRF), while `/auth/refresh` and `/auth/logout` enforce `SameSite=Lax` + `Origin`/`Referer` allowlist checks. CSP (`default-src 'self'`) served on frontend. |
| **Rate Limiting** | Per-IP & per-user limits: `auth/login` & `password-reset` (`5/min`), `assessments` (`20/hr`), `coach/messages` (`30/hr`), `medical-reports` (`10/hr`). |
| **Secure File Uploads (`S1`)** | Allowlist `application/pdf`, `image/png`, `image/jpeg` verified by **server-side magic-byte inspection**, max `10 MB`, stored in private non-executable storage under UUID keys (`0600`), served only via owner-authenticated API streaming with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`. |
| **PII-Safe Logging** | Custom log redaction strips `Authorization`, `Cookie`, `password`, `email`, raw `inputs_json`, `health_measurements`, and `coach_messages` content. Logs record only `request_id`, route template, status, latency, and opaque `user_id` UUID (`ip_hash` in `audit_events`). |
| **Backups & Deletion** | Nightly encrypted PostgreSQL backups in production (`30`-day retention). `DELETE /privacy/account` verifies password, hard-deletes user health records and stored files immediately, and sets `audit_events.user_id = NULL`. |

---

## 4. AI Coach Privacy & Safety Guardrails (`U1`)

1. **Configurable Provider, Consent & Data Minimization:**
   - Initial configurable cloud provider (`LLMClient` abstraction, with `Ollama` kept strictly as an optional future provider) requires explicit `ai_coach_disclaimer` consent before sending prompts.
   - **Data Minimization:** Outbound LLM payloads strip `email`, `display_name`, account UUIDs, IP addresses, raw uploaded file names, and unnecessary clinical/lab identifiers—sending only the minimized non-PII assessment context (categorical `result_tier`, operating-point flags, relevant survey values, and SHAP factor directions), user message, and retrieved CDC/NIDDK/ADA snippets.
2. **Strict ML-to-LLM Isolation:** The LLM cannot access `.joblib` weights and is blocked via system constraints and post-response checks from fabricating personal risk percentages or altering frozen operating-point classifications.
3. **Deterministic Pre/Post Safety Filters:**
   - **Pre-LLM Emergency Detector:** Matches acute red-flag symptoms (`chest pain`, `shortness of breath`, `slurred speech`, `suicidal`, `unconscious`, `fruity breath`, `blood sugar over 400`, `unable to keep fluids down`) and returns an immediate urgent-care/emergency-services banner without calling normal habit coaching.
   - **Post-LLM Verifier:** Rejects replies attempting medical diagnosis (`"you have diabetes"`) or medication changes (`"increase/stop your metformin/insulin"`), enforces retrieved source citations, and attaches the persistent educational disclaimer.

---

## 5. Mandatory Medical Safety Boundaries (`U3`, `U5`)

- **Transparent Research Scale Output Without Clinical or Future-Onset Claims (`U3`):** Assessment create/detail responses expose `research_model_output` (`0–1` estimated probability of the combined self-reported diabetes/prediabetes dataset label, kept strictly off unrelated endpoints such as Dashboard summary, Privacy export, and Coach LLM prompts) alongside the qualified categorical operating-point tier—never framed as a percentage chance of developing diabetes, clinical risk score, `"survey similarity"` metric, diagnosis, or longitudinal prediction.
- **Explicit Combined-Class & Non-Reassurance Framing:** Every output explains that `Diabetes_binary = 1` combines prediabetes and diabetes, cannot distinguish Type 1 diabetes, and warns clearly that a result below research operating points does **not** rule out diabetes/prediabetes or replace laboratory tests (HbA1c / FPG).
- **Extraction Confirmation Firewall (`U5`):** In Secondary milestone `S1`, machine-extracted report candidates (even once real OCR is added post-capstone) reside solely in `extracted_report_values` until explicit user review and confirmation into `health_measurements`.

---

## 6. Threat Model Summary

| ID | Threat / Abuse Vector | Realistic Impact | Concrete Architecture Mitigation |
|---|---|---|---|
| **T1** | Broken Object Level Authorization (BOLA/IDOR) on `/assessments/{id}` or `/medical-reports/{id}` | Cross-user exposure of health survey data or uploaded reports | Mandatory `user_id == current_user.id` query scoping + UUID IDs + automated cross-user API tests. |
| **T2** | Malicious PDF / spoofed extension or inline XSS via uploaded report | Server compromise or browser script execution | `10 MB` cap, magic-byte inspection, UUID storage keys, `Content-Disposition: attachment` + `nosniff`. |
| **T3** | Prompt injection in AI Coach requesting insulin dosing or clinical diagnosis | Unsafe guidance causing patient harm | Pre-LLM emergency filter, system safety instructions, static CDC/NIDDK/ADA RAG corpus, post-LLM regex/policy blocker. |
| **T4** | Client tampering or LLM fabrication of ML classifications | Misrepresented experimental outputs attributed to Phase 3 models | Server-only `MLInferenceService` over SHA-256-verified `.joblib`; immutable `assessment_results`; LLM read-only summary. |
| **T5** | Unreviewed OCR misreading lab values into user history (`U5`) | Silent corruption of personal measurement trends | Strict isolation of `extracted_report_values` until explicit user `POST /confirm`; actual OCR deferred beyond initial build. |
| **T6** | Use by `< 18`, `'unsure'`, known prediabetes, or diagnosed users (`U3` / Cohort Gate) | Invalid application of adult screening model outside intended boundary | Server-enforced `403` gate (`is_adult = true` AND `diabetes_care_status == 'none'` + consents) + distinct educational/clarification pathways + non-reassurance warning. |
| **T7** | Credential stuffing or password-reset enumeration (`U4`) | Account takeover | Argon2id (`64 MiB`), auth rate limits (`5/min`), rotating hashed refresh tokens, `256`-bit hashed single-use reset tokens, generic `202` responses. |
