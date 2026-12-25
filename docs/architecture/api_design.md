# DiaPrevent — REST API Design Specification

**Document:** `docs/architecture/api_design.md`  
**Status:** Phase 4 — Product Architecture & Technical Design (Pre-Implementation, Review-Corrected)  
**Base Prefix:** `/api/v1`  
**Content Format:** `application/json` (`multipart/form-data` for report file upload)

---

## 1. Conventions, Versioning & Error Contract

- **Authentication:** Short-lived JWT Bearer access token (`15 min`) + `HttpOnly; Secure; SameSite=Lax` refresh cookie (`7 days`) scoped to `/api/v1/auth/refresh` and `/api/v1/auth/logout`.
- **Ownership Enforcement:** Every resource query filters explicitly by `current_user.id`; unauthorized access returns `404` or `403` without leaking existence of another user's records.
- **Standard Error Envelope:**
  ```json
  {
    "error": {
      "code": "KNOWN_PREDIABETES_PATHWAY",
      "message": "The experimental BRFSS model is disabled for users with known prediabetes or diagnosed diabetes.",
      "details": { "pathway": "prediabetes_support" },
      "request_id": "req_8f21a90c4e12"
    }
  }
  ```

---

## 2. Authentication (`/api/v1/auth`) — **Core MVP**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `POST` | `/auth/register` | Create user, profile, initial consents | Public | `201`, `409 EMAIL_EXISTS`, `422 WEAK_PASSWORD / MISSING_CONSENT` |
| `POST` | `/auth/login` | Authenticate credentials, issue tokens | Public | `200`, `401 INVALID_CREDENTIALS`, `429 RATE_LIMITED` |
| `POST` | `/auth/refresh` | Rotate refresh cookie & issue new access token | Refresh Cookie | `200`, `401 TOKEN_REVOKED_OR_EXPIRED` |
| `POST` | `/auth/logout` | Revoke current refresh session & clear cookie | Bearer + Cookie | `204` |
| `POST` | `/auth/password-reset/request` | Issue `256`-bit hashed token via dev email sink or configured SMTP | Public | `202` (generic response prevents email enumeration), `429` |
| `POST` | `/auth/password-reset/confirm` | Verify single-use reset token, update Argon2id hash, revoke all sessions | Public | `200`, `400 INVALID_OR_EXPIRED_TOKEN`, `422 WEAK_PASSWORD` |

### Example: `POST /api/v1/auth/register`
- **Request:**
  ```json
  {
    "email": "alex.rivera@example.edu",
    "password": "StrongPassphrase!2026",
    "display_name": "Alex",
    "is_adult_attested": true,
    "diabetes_care_status": "none",
    "consents": [
      { "consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": true },
      { "consent_type": "research_ml_disclaimer", "policy_version": "2026.1", "accepted": true }
    ]
  }
  ```
- **Response (`201 Created`):**
  ```json
  {
    "user": { "id": "0194...", "email": "alex.rivera@example.edu", "is_adult": true, "diabetes_care_status": "none", "pathway": "adult_assessment" },
    "access_token": "<jwt>",
    "token_type": "bearer",
    "expires_in_sec": 900
  }
  ```

---

## 3. User Profile & Basic Dashboard (`/api/v1/profile`, `/api/v1/dashboard`) — **Core MVP**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `GET` | `/profile` | Fetch profile, care status, resolved pathway (`adult_assessment`, `status_clarification_educational`, `prediabetes_support`, `diagnosed_support`, `pediatric_blocked`) & consent statuses | Bearer | `200`, `401` |
| `PATCH` | `/profile` | Update `display_name`, `preferred_units`, `diabetes_care_status`, defaults | Bearer | `200`, `422 INVALID_CARE_STATUS` |
| `GET` | `/dashboard/summary` | Aggregate latest categorical result, history timeline, educational notices (plus secondary logs when enabled) | Bearer | `200` (omits fabricated defaults when empty) |

---

## 4. Experimental Diabetes-Status Assessments (`/api/v1/assessments`) — **Core MVP**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `GET` | `/assessments/schema` | Return exact `21`-feature ordered schema, valid bounds, and research limitations | Bearer | `200` |
| `POST` | `/assessments` | Validate `21` features, enforce `18+` & `none` care status + consents, run `MLInferenceService` | Bearer | `201`, `403`, `422 DOMAIN_VALIDATION_ERROR`, `503 MODEL_ARTIFACT_UNAVAILABLE` |
| `GET` | `/assessments` | Paginated user assessment history (`limit`, `offset`) | Bearer | `200` |
| `GET` | `/assessments/{assessment_id}` | Detailed saved inputs, `research_model_output`, categorical result tier, operating-point flags, SHAP factors & limitations | Bearer | `200`, `404 NOT_FOUND` |

### Example: `POST /api/v1/assessments`
- **Request:**
  ```json
  {
    "include_local_shap": true,
    "inputs": {
      "Smoker": 0, "PhysActivity": 1, "Fruits": 1, "Veggies": 1, "HvyAlcoholConsump": 0,
      "HighBP": 1, "HighChol": 0, "CholCheck": 1, "Stroke": 0, "HeartDiseaseorAttack": 0,
      "GenHlth": 3, "MentHlth": 2, "PhysHlth": 0, "DiffWalk": 0, "AnyHealthcare": 1,
      "NoDocbcCost": 0, "BMI": 28, "Age": 7, "Sex": 0, "Education": 5, "Income": 6
    }
  }
  ```
- **Response (`201 Created`):**
  *(Per updated decision `U3`, assessment create/detail responses return both the exact persisted `research_model_output` on the `0–1` dataset label scale and the qualified categorical operating-point tier, never framed as a personal risk percentage or future diabetes prediction.)*
  ```json
  {
    "assessment_id": "a71b...",
    "created_at": "2026-12-17T06:00:00Z",
    "result": {
      "model_family": "xgboost",
      "config_id": "xgb_d5_lr0.05_unweighted",
      "experiment_id": "C",
      "protocol_version": "phase3_v1",
      "artifact_sha256": "6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF",
      "research_model_output": 0.194218,
      "result_tier": "research_screening_band",
      "result_tier_label": "Meets Research Screening Operating Point",
      "meets_screening_operating_point": true,
      "meets_f1_operating_point": false,
      "research_operating_points": {
        "tau_screen": 0.16,
        "tau_f1": 0.23,
        "classification_note": "Research operating points selected on Phase 3 validation data—not clinical diagnostic thresholds."
      },
      "combined_class_explanation": "Positive predictions in the training dataset (Diabetes_binary = 1) combine self-reported prediabetes and diabetes among U.S. adults.",
      "non_reassurance_notice": "Even a result below research operating points does not rule out prediabetes or diabetes; only laboratory testing (such as HbA1c or fasting plasma glucose) can evaluate clinical status.",
      "calibration_and_uncertainty_note": "Cross-sectional BRFSS 2014 adult dataset (13.93% positive rate; ~32.4% PPV at tau_screen=0.16 on held-out Phase 3 test data). This model is experimental and not clinically validated.",
      "shap_explanation": {
        "output_scale": "log_odds_raw",
        "base_value": -2.6948,
        "top_positive_factors": [
          { "feature": "HighBP", "domain_group": "H", "shap_value": 0.341 }
        ],
        "top_negative_factors": [
          { "feature": "HighChol", "domain_group": "H", "shap_value": -0.195 }
        ],
        "caveat": "SHAP values explain model statistical weights on your survey answers, not medical causation."
      },
      "disclaimer": "Experimental research output only — not a personal diabetes-risk score, clinical diagnosis, or future-onset prediction."
    }
  }
  ```
- **Error Cases (`403`, `422`, `503`):**
  - `403 PEDIATRIC_ASSESSMENT_BLOCKED` (`is_adult = false`).
  - `403 CARE_STATUS_CLARIFICATION_REQUIRED` (`diabetes_care_status == 'unsure'` — routes user to `status_clarification_educational` pathway encouraging professional evaluation).
  - `403 KNOWN_PREDIABETES_PATHWAY` (`diabetes_care_status == 'prediabetes'`).
  - `403 DIAGNOSED_USER_PATHWAY` (`diabetes_care_status IN ('diagnosed_type2', 'diagnosed_type1', 'diagnosed_gestational', 'diagnosed_other')`).
  - `403 MISSING_REQUIRED_CONSENT` if `research_ml_disclaimer` or `privacy_policy` is not accepted.
  - `422` if any binary `∉ {0, 1}`, `GenHlth ∉ 1..5`, `Age ∉ 1..13`, `Education ∉ 1..6`, `Income ∉ 1..8`, `MentHlth/PhysHlth ∉ 0..30`, or `BMI ∉ [10, 100]`.
  - `503 MODEL_ARTIFACT_UNAVAILABLE` if `MODEL_BUNDLE_DIR` files are absent or fail SHA-256 verification.

---

## 5. AI Health Coach (`/api/v1/coach`) — **Core MVP**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `POST` | `/coach/conversations` | Start chat thread (requires `ai_coach_disclaimer` consent; optional `assessment_id` ownership check) | Bearer | `201`, `403 MISSING_COACH_CONSENT`, `404 ASSESSMENT_NOT_FOUND` |
| `GET` | `/coach/conversations` | List user's conversations | Bearer | `200` |
| `GET` | `/coach/conversations/{conv_id}/messages` | Fetch message history with citations | Bearer | `200`, `404` |
| `POST` | `/coach/conversations/{conv_id}/messages` | Send prompt; enforce consent, pre/post safety filters, minimized data, and RAG citations | Bearer | `200`, `403`, `422 EMPTY_OR_TOO_LONG`, `429 RATE_LIMITED`, `503 LLM_UNAVAILABLE` |

### Example: `POST /api/v1/coach/conversations/{conv_id}/messages` Response (`200 OK`)
```json
{
  "message": {
    "id": "msg_9c12...",
    "role": "assistant",
    "content": "Your saved assessment met the experimental research screening operating point, with self-reported high blood pressure contributing upward in the model's statistical weighting. Because this model is based on cross-sectional adult survey responses combining prediabetes and diabetes rather than a medical test, discussing a standard HbA1c or fasting glucose test with a healthcare professional is an appropriate next step.",
    "citations": [
      { "source_id": "cdc_prediabetes_testing", "title": "CDC Prediabetes & Testing Overview", "url": "https://www.cdc.gov/diabetes/diabetes-testing/index.html" }
    ],
    "emergency_triggered": false,
    "disclaimer": "Educational information only — not medical advice, diagnosis, or prescription guidance."
  }
}
```

---

## 6. Privacy, Consents & Account Lifecycle (`/api/v1/privacy`) — **Core MVP**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `GET` | `/privacy/export` | Stream downloadable JSON archive of all user records | Bearer | `200`, `429` |
| `POST` | `/privacy/consents` | Record accepted/revoked consent (`privacy_policy`, `research_ml_disclaimer`, `ai_coach_disclaimer`) | Bearer | `201`, `422` |
| `DELETE` | `/privacy/account` | Re-authenticate password, purge DB rows + storage objects, retain anonymized `audit_events` row | Bearer + Password | `204`, `401 INVALID_PASSWORD` |

---

## 7. System Health (`/health`) — **Core MVP**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `GET` | `/health/live` | Liveness probe confirming FastAPI process is up | Public | `200` |
| `GET` | `/health/ready` | Readiness probe verifying DB connectivity and SHA-256 verified ML bundle | Public | `200`, `503` (`model_bundle_missing` or `db_unavailable`) |

---

## 8. Health Measurements (`/api/v1/measurements`) — **Secondary Extension (`S1`)**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `POST` | `/measurements` | Record manual health reading (`source_type="user_entered"`) | Bearer | `201`, `422 INVALID_RANGE_OR_UNIT` |
| `GET` | `/measurements` | List readings filtered by `measurement_type`, `from`, `to` | Bearer | `200` |
| `DELETE` | `/measurements/{measurement_id}` | Delete user-entered measurement | Bearer | `204`, `404` |

---

## 9. Medical Reports (`/api/v1/medical-reports`) — **Secondary Extension (`S1`, OCR Deferred)**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `POST` | `/medical-reports` | Upload PDF/PNG/JPEG (`<= 10 MB`), validate magic bytes, invoke `ReportExtractionAdapter` | Bearer | `202`, `413 FILE_TOO_LARGE`, `415 UNSUPPORTED_MEDIA_TYPE`, `422 MAGIC_BYTES_MISMATCH` |
| `GET` | `/medical-reports` | List uploaded reports & extraction statuses | Bearer | `200` |
| `GET` | `/medical-reports/{report_id}` | Get report metadata & `extracted_report_values` (`pending`/`confirmed`) | Bearer | `200`, `404` |
| `GET` | `/medical-reports/{report_id}/download` | Owner-authenticated download (`Content-Disposition: attachment`) | Bearer | `200`, `404` |
| `POST` | `/medical-reports/{report_id}/confirm` | Confirm/edit/reject candidates and promote confirmed items to `health_measurements` | Bearer | `200`, `409 ALREADY_CONFIRMED`, `422` |
| `DELETE` | `/medical-reports/{report_id}` | Delete stored file & unconfirmed candidates | Bearer | `204`, `404` |

---

## 10. Basic Activity & Lifestyle Logs (`/api/v1/lifestyle`) — **Secondary Extension (`S2`)**

| Method | Route | Purpose | Auth | Key Status / Error Cases |
|---|---|---|---|---|
| `POST` | `/lifestyle/activities` | Log activity (`walking`, `running`, `cycling`, `football`, `other`) | Bearer | `201`, `422` |
| `GET` | `/lifestyle/activities` | List activities (`from`, `to`) | Bearer | `200` |
| `PUT` | `/lifestyle/daily/{log_date}` | Upsert daily sleep hours, quality, and `habits_json` | Bearer | `200`, `422` |
| `GET` | `/lifestyle/summary` | Simple weekly activity and sleep consistency summary | Bearer | `200` |
