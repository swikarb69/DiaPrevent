# DiaPrevent — Final Project Handover Report

- **Document:** `docs/handover/final_project_handover.md`
- **Phase:** Phase 6.8 — Final Project Handover & Closure
- **Repository:** [https://github.com/swikarb69/DiaPrevent](https://github.com/swikarb69/DiaPrevent) (`main`)
- **Production Frontend:** `https://diaprevent-web.onrender.com`
- **Production Backend:** `https://diaprevent-api.onrender.com`
- **Public Model Release:** `https://github.com/swikarb69/DiaPrevent/releases/tag/v1.0.0-model-bundle`
- **Academic Readiness Status:** **`READY`** *(Research, engineering, security hardening, and ₹0/month public deployment verified end-to-end)*

> [!IMPORTANT]
> **Mandatory Research & Medical Boundary Notice:** DiaPrevent is an **academic capstone research and health-education platform**, **not** clinical diagnostic software. The dataset is cross-sectional adult CDC BRFSS data (`18+`), `Diabetes_binary = 1` combines prediabetes and diabetes, models do **not** predict future disease onset or diagnose diabetes, SHAP attributions are associative rather than causal, and frozen operating points (`0.16`, `0.23`) are research thresholds rather than clinical thresholds.

---

## 1. Project Overview and Purpose

DiaPrevent (**AI-Assisted Diabetes-Status Assessment & Preventive Health Education Platform**) bridges two goals in an academic software-engineering capstone:
1. **Leakage-Controlled Epidemiological Machine Learning:** Evaluating how self-reported lifestyle indicators, cardiometabolic/health-status markers, and demographic covariates interact when classifying adult cross-sectional diabetes/prediabetes status under strict group-aware data partitioning.
2. **Safeguarded Full-Stack Web Delivery:** Translating the validated research model (`XGBoost Primary C`) into an interactive public-facing platform (`https://diaprevent-web.onrender.com`) with strict cohort eligibility gating, fail-closed SHA-256 artifact checks, qualified categorical output framing, interventional SHAP explanations, privacy/consent controls, and a guardrail-enforced Gemini AI Health Coach.

---

## 2. Research Question and Academic Contribution

- **Primary Research Question:** *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"*
- **Key Contributions:**
  - **Dual-Control Splitting Methodology:** Prevents the `12.99%` covariate-profile test leakage observed under naive random splitting while keeping identical held-out test indices (`n = 37,867`) for valid Holm–Bonferroni paired inference across models and feature blocks, complemented by `6` reduced-signature sensitivity splits and a `229,474`-row deduplicated split.
  - **Quantifying Redundancy & Mediation:** Demonstrates empirically across `57` training runs (Logistic Regression, Random Forest, XGBoost) that health-status indicators dominate discrimination (`C vs. A`: `+0.1536` to `+0.1694` PR-AUC, `p_holm = 0.0240`), whereas adding `5` binary lifestyle variables onto `H+D` (`C vs. B`) yields a statistically significant yet tiny incremental gain in XGBoost (`+0.0038`, `p_holm = 0.0360`) and Logistic Regression (`+0.0028`, `p_holm = 0.0240`), and non-significant gain in Random Forest (`+0.0027`, `p_holm = 0.1000`).
  - **Calibration Anomaly Audit:** Isolates how class-weighted training (`scale_pos_weight = 6.1845`) induces a `+ln(w) = +1.8220` prior-odds log-odds shift (e.g., `Primary C-S2 XGBoost` `Brier = 0.1827`), guiding strict separation between calibrated unweighted classification and raw probability displays.

---

## 3. Dataset Source, DOI, Sample Size, Target Definition, and Limitations

- **Official Source:** UCI Machine Learning Repository — **CDC Diabetes Health Indicators** ([UCI ID: 891](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators), DOI: `10.24432/C53919`), derived from the CDC Behavioral Risk Factor Surveillance System (`BRFSS 2014`) annual adult telephone survey.
- **Sample Dimensions:** `253,680` rows × `22` `int64` columns (`21` predictors + `Diabetes_binary`), **`0` missing values**, raw CSV SHA-256 `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`.
- **Target Variable (`Diabetes_binary`):**
  - `0` (No reported diabetes): `218,334` rows (`86.0667%`)
  - `1` (**Prediabetes or diabetes combined**): `35,346` rows (`13.9333%`)
  - Class imbalance ratio: **`6.18 : 1`**.
- **Documented Limitations:** Cross-sectional self-reported telephone survey (recall/social-desirability bias); adult-only population (`Age >= 1`, `18–24` floor — excludes minors); combines Type 1, Type 2, gestational, and prediabetes into binary `1`; `24,206` exact `22`-column duplicates (`9.54%`) and `1,566` conflicting-label `21`-feature profiles (`0.65%` Bayes noise floor) without persistent respondent IDs; demographic skew (`35.63%` income >= `$75k`, `42.31%` college graduates). Cannot predict future onset.

---

## 4. Feature Groups and Preprocessing

- **Domain Partitions (`21` Predictors):**
  - **Lifestyle (`L`, 5):** `Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`
  - **Health Indicators (`H`, 12):** `HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, `BMI`
  - **Demographics (`D`, 4):** `Age`, `Sex`, `Education`, `Income`
- **Sensitivity Tracks:** `S1` excludes healthcare-access flags (`CholCheck`, `AnyHealthcare`, `NoDocbcCost`); `S2` further excludes downstream functional status (`GenHlth`, `DiffWalk`, `PhysHlth`).
- **Ten Pre-Registered Experiments:** `D0` (`4`), `A0` (`5`), `B0` (`12`), `A` (`9`), `B` (`16`), `C` (`21`), `B-S1` (`13`), `C-S1` (`18`), `B-S2` (`10`), `C-S2` (`15`).
- **Leakage-Safe Preprocessing:** Identifier columns (`row_id`, `source_row_id`, `dedup_row_id`, `group_id`, `ID`) are dropped before fitting. `sklearn.pipeline.Pipeline` wraps unfitted `ColumnTransformer` preprocessors fitted strictly on `X_train` (`OneHotEncoder` + `StandardScaler` for Logistic Regression = `49` columns in `C`; native integer/unscaled features for trees = `21` columns). No SMOTE/synthetic resampling is applied.

---

## 5. Model Development and Selection

Each of the `19` experiment tracks (`10` primary on `177,902 / 37,911 / 37,867`, `6` own-signature sensitivity, `3` deduplicated = `57` total model runs) evaluated a pre-specified `8`-configuration grid (`random_state = 42`):
- **Logistic Regression:** `C` in `{0.01, 0.1, 1.0, 10.0}` × `class_weight` in `{None, "balanced"}` (`lbfgs`, `max_iter=1000`).
- **Random Forest:** `max_depth` in `{10, 16}` × `min_samples_leaf` in `{5, 20}` × `class_weight` in `{None, "balanced_subsample"}` (`n_estimators=200`).
- **XGBoost:** `max_depth` in `{3, 5}` × `learning_rate` in `{0.05, 0.1}` × `scale_pos_weight` in `{1.0, n_neg/n_pos}` (`n_estimators=300`, `subsample=0.8`, `colsample_bytree=0.8`, `eval_metric="aucpr"`, `tree_method="hist"`).

Winners were selected strictly by `validation PR-AUC` with deterministic tie-breakers prior to any test-set inspection. **Selected Runtime Model:** `XGBoost Primary C` (`xgb_d5_lr0.05_unweighted`).

---

## 6. Primary Research Results and Evaluation Metrics

Evaluated once on the held-out `primary_c` test set (`n = 37,867`; `32,576` negative / `5,291` positive; chance PR-AUC baseline = `0.139726`):

| Primary `C` Model (`n = 37,867`) | Config ID | PR-AUC `[95% CI]` | ROC-AUC `[95% CI]` | Brier | $\tau^*_{\text{screen}}$ (Rec / Spec) | $\tau^*_{\text{F1}}$ (F1) |
|---|---|---:|---:|---:|---|---|
| **XGBoost (`Primary C` Winner)** | `xgb_d5_lr0.05_unweighted` | **`0.4383 [0.4263, 0.4503]`** | **`0.8311 [0.8257, 0.8364]`** | **`0.0966`** | `0.16` (`0.7501` / `0.7463`) | `0.23` (`0.4702`) |
| **Random Forest (`Primary C`)** | `rf_d16_leaf20_unweighted` | `0.4359 [0.4236, 0.4481]` | `0.8293 [0.8236, 0.8346]` | `0.0970` | `0.17` (`0.7411` / `0.7496`) | `0.23` (`0.4729`) |
| **Logistic Regression (`Primary C`)** | `lr_c0.1_unweighted` | `0.4159 [0.4046, 0.4297]` | `0.8248 [0.8193, 0.8301]` | `0.0983` | `0.15` (`0.7507` / `0.7376`) | `0.21` (`0.4633`) |

Holm–Bonferroni paired bootstrap inference (`B = 1,000`, `m = 24`) established `19/24` significant PR-AUC contrasts and `24/24` significant ROC-AUC contrasts (`XGBoost vs. Random Forest` PR-AUC differences were not statistically significant, `p_holm >= 0.2160`).

---

## 7. Calibration and Research Operating Points

- **Native Calibration (`XGBoost Primary C`, no post-hoc scaling):** Brier score `0.0966` (`0.096558`, BSS `+0.1967` vs. climatology `0.1202`), logistic calibration slope **`0.9973`**, intercept-at-slope-1 `+0.0061`, and **quantile ECE `0.0041`** (`0.004121`).
- **Research Operating Points:**
  - **Screening Threshold:** `tau_screen = 0.16` (maximizes specificity subject to validation recall `>= 0.75`; test `PPV ~32.4%`, `1,322` of `5,291` positive test cases fell below `0.16`).
  - **Balanced F1 Threshold:** `tau_f1 = 0.23` (`test PPV ~38.0%`).
  - Default `0.50` cutoff recall on `Primary C` XGBoost drops to `0.1642`, confirming why imbalanced operating-point calibration is critical. Weighted winners (such as `XGBoost C-S2`, `Brier = 0.1827`) are never displayed as probabilities.

---

## 8. SHAP Explainability and Non-Causal Interpretation

Interventional SHAP (`SHAP 0.51.0`, `100`-row training background, additivity error `<= 5.48e-6` for XGBoost) identifies identical top-5 predictors across all three model families in `Primary C` (`~70%–73%` attribution): `GenHlth` (`19.75%`), `Age` (`14.69%`), `BMI` (`14.02%`), `HighBP` (`12.31%`), and `HighChol` (`10.09%` in `XGB C`). Lifestyle block attribution contracts from `26.55%` (`XGB A`) to `5.04%` (`XGB C`) and rebounds to `9.78%` when `S2` removes clinical symptom surrogates. **SHAP quantifies statistical model reliance, not biological causation** (exemplified by inverse `HvyAlcoholConsump` SHAP correlations `-0.3880` due to post-diagnosis behavioral abstention/reporting).

---

## 9. System Architecture

DiaPrevent runs as a cleanly separated SPA + modular monolith (detailed diagrams in [`final_system_architecture.md`](final_system_architecture.md)):
- **Static SPA Edge (`diaprevent-web`):** React `18`, TypeScript `~5.6`, Vite `6`, Tailwind CSS `3`, React Router `7.18.8`; serves static bundles and rewrites `/api/*` and `/health/*` to `diaprevent-api`.
- **FastAPI Backend (`diaprevent-api`):** Modular monolith (`api -> schemas -> services -> db/models`), SQLAlchemy `2.0`, Alembic (`001_mvp_core`, `10` Core MVP tables), in-process `MLInferenceService`, static RAG retriever, `GeminiLLMClient`, and `SmtpEmailTransport`.

---

## 10. Backend, Frontend, ML, Database, and AI Coach Components

- **Backend (`backend/app/`):** Health probes (`/health/live`, `/health/ready`, `/health/integrations`), Auth & Refresh/Reset (`/api/v1/auth/*`), Profile & Eligibility (`/api/v1/profile`), Privacy Ledger/Export/Deletion (`/api/v1/privacy/*`), Dashboard (`/api/v1/dashboard/summary`), 21-Feature ML Assessments (`/api/v1/assessments/*`), and Coach (`/api/v1/coach/*`).
- **Frontend (`frontend/src/`):** `AuthPage`, `DashboardPage`, `AssessmentWizardPage` (with metric/imperial integer BMI helper), `AssessmentDetailPage` (`ResultCard` + SHAP), `CoachPage`, and `SettingsPage` (`Consent Audit Ledger`, JSON download, irreversible deletion).
- **ML Runtime (`MLInferenceService`):** Downloads/verifies `diaprevent-model-bundle-v1.tar.gz` via [`ensure_model_bundle.py`](../../backend/scripts/ensure_model_bundle.py) (`HTTPS`-only, `25 MB` cap, TarSlip guard, `allow_pickle=False`), verifies SHA-256 checksums, suppresses raw `predicted_probability`, and returns qualified categorical tiers + directional SHAP factors.
- **Database (`Neon PostgreSQL` / SQLite Dev):** `10` MVP tables (`users`, `auth_sessions`, `password_reset_tokens`, `user_profiles`, `user_consents`, `assessments`, `assessment_results`, `coach_conversations`, `coach_messages`, `audit_events`) implemented in `001_mvp_core`; secondary health-tracking extensions (`002`) remain cleanly deferred per Phase 4 scope.
- **AI Coach (`coach_service.py` / `coach_safety.py` / `rag_service.py`):** Requires explicit `ai_coach_disclaimer` consent; enforces deterministic pre-LLM acute emergency short-circuit (`911`), strict PII minimization, static CDC/NIDDK/ADA/WHO retrieval, `gemini-3.5-flash-lite` inference, and post-LLM diagnosis/dosing blocking without mutating persisted ML predictions.

---

## 11. Authentication, Privacy, Consent, and Security Controls

- **Password & Session Lifecycle:** `12–128` char passwords hashed with Argon2id (`t=3, m=65536 KiB, p=2`); dummy hash verification prevents account timing enumeration; short-lived `HS256` Bearer access JWTs (`15` min) live strictly in React memory (zero `localStorage`/`sessionStorage`); rotating `256`-bit opaque refresh tokens live in `HttpOnly; Secure; SameSite=Lax` cookies with family revocation on reuse.
- **API & Edge Hardening (Phase 6.5 / 6.5.1):** Opt-in right-to-left `TRUSTED_PROXY_COUNT` IP parsing, bounded `10,000`-key LRU rate limiter, pure-ASGI `1 MiB` `MaxRequestBodySizeMiddleware` (`413`), fail-closed staging/production `Origin`/`Referer` CSRF enforcement on cookie routes, disabled `/docs`/`/redoc`/`/openapi.json` in production, HSTS/CSP/XFO/nosniff headers, redacted JSON logging, and `react-router-dom@7.18.8` (`0` production npm vulnerabilities; `0` `pip-audit` vulnerabilities).
- **Eligibility & Privacy Governance:** Registration leaves all consents unchecked; ML endpoints block minors (`<18`), `'unsure'`, `'prediabetes'`, and diagnosed users (`403`); self-service JSON export excludes secret hashes; password-confirmed deletion cascades user records while setting `audit_events.user_id = NULL`.

---

## 12. Deployment Architecture and Public URLs

| Component | Public Endpoint / Reference | Plan / Cost |
|---|---|---|
| **Frontend Static Site** | `https://diaprevent-web.onrender.com` (`srv-dck1mkugekts739mdqk0`) | Render Static Site — **Free (`₹0`)** |
| **Backend Docker API** | `https://diaprevent-api.onrender.com` (`srv-dck1mkugekts739mdqlg`) | Render Web Service — **Free (`₹0`)** |
| **Public Model Bundle** | `https://github.com/swikarb69/DiaPrevent/releases/tag/v1.0.0-model-bundle` (`C3070D6E...`) | GitHub Releases — **Free (`₹0`)** |
| **Production Database** | Neon Free Project `delicate-term-83448754` (`production`, `001_mvp_core`) | Neon Free — **Free (`₹0`)** |
| **AI Coach & SMTP** | Google Gemini (`gemini-3.5-flash-lite`) + Gmail `smtp.gmail.com:587` (STARTTLS) | Free Tiers — **₹0** |

---

## 13. Free-Tier Infrastructure and Operational Limitations

- **Monthly Budget Verified:** **`₹0 / $0`** (zero paid plans, trials, Redis instances, or billable add-ons).
- **Cold Starts:** `diaprevent-api` sleeps after ~15 minutes of idle time; initial wake-up takes ~30–60 seconds while downloading/initializing `/app/bundle` and SHAP.
- **Process-Local State:** Render Free runs single-worker (`UVICORN_WORKERS=1`) inside `512 MB` RAM; in-memory sliding-window rate limits reset upon container restart or idle sleep.
- **External Provider Quotas:** Gemini free tier enforces per-minute/daily request caps (`429` fails closed cleanly as `503 LLM_UNAVAILABLE`); Gmail App Password enforces personal daily mail limits.

---

## 14. Test Coverage and Verified Acceptance Evidence

- **Local Regression Suite (Phase 6.7):**
  - `pytest tests/ backend/tests -v`: **`177 passed, 0 failed, 3 skipped`** (`103.67s`; skipped: opt-in live LLM E2E & two PostgreSQL tests when external env flags omitted).
  - `ruff check` & `ruff format --check` (`75` files), `mypy backend/app` (`50` files), `npm --prefix frontend test` (`7` Vitest specs), `npm --prefix frontend run build` (`tsc -b && vite build`), and `git ls-files "*.env*" "*secret*"` all passed.
- **Dependency Audits (Phase 6.5.1):** `npm --prefix frontend audit --omit=dev` → **`0` vulnerabilities**; isolated `pip-audit` (`143` `.venv` frozen packages / `56` `requirements.txt` packages) → **`0` vulnerabilities** (`6` dev-only Vitest/esbuild tooling advisories remain outside production `dist/`).
- **Live Cloud Acceptance (Phase 6.7, [`phase6_7_production_acceptance.md`](../../reports/phase6_7_production_acceptance.md)):** Verified live HTTPS health probes, GitHub Release SHA-256 checksums, security headers, `413` payload rejection, `403` pediatric/unsure blocks, low/high synthetic ML band separation, IDOR `404` isolation, live Gemini Coach (`3` citations + emergency short-circuit), and full Chromium desktop & mobile (`390x844`) E2E flow with clean deletion of all synthetic test data.

---

## 15. Known Limitations and Items Explicitly Not Tested

- **Not Tested in Phase 6.7:** Direct Render control-plane API (`/services`, `/deploys`, `/logs`) and container RAM metrics after `.env.render` deletion in Phase 6.6 (previously verified live in Phase 6.6 on commit `0d9c9fa0`); outbound live Gmail password-reset dispatch during Phase 6.7 (intentionally skipped to avoid unsolicited mail; controlled Gmail STARTTLS password-reset E2E passed in Phase 6.4 and `/health/integrations` reports `smtp: available`).
- **Deferred MVP Scope:** OCR medical-report parsing and manual biomarker/activity tables (`002_secondary_tracking`), distributed Redis rate limiting, and longitudinal prospective clinical validation.

---

## 16. Local Development Instructions

```powershell
git clone https://github.com/swikarb69/DiaPrevent.git
cd DiaPrevent
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r backend/requirements.txt
npm --prefix frontend install

# Reproduce data + trained artifacts + runtime bundle (optional if only verifying locally)
.\.venv\Scripts\python.exe src/data/acquire_dataset.py
.\.venv\Scripts\python.exe -m src.data.prepare_datasets
.\.venv\Scripts\python.exe -m src.models.xgboost
.\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py --verify-only

# Configure backend/.env (SQLite or local PG + MODEL_BUNDLE_DIR=../artifacts/bundle), then start:
cd backend; ..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# Separate terminal:
npm --prefix frontend run dev
```

---

## 17. Faculty Demonstration Instructions

Follow the step-by-step live public demonstration script, timing cues, synthetic inputs, and fallback contingency plans in [`docs/handover/faculty_demo_guide.md`](faculty_demo_guide.md) (local offline walkthrough preserved in [`demo_guide.md`](demo_guide.md)).

---

## 18. Research Reproducibility References

- **UCI Dataset DOI:** `10.24432/C53919` (`UCI ID: 891`, CDC BRFSS 2014)
- **Research Paper:** [`docs/research/diaprevent_research_paper.md`](../research/diaprevent_research_paper.md) ([PDF](../research/diaprevent_research_paper.pdf), [DOCX](../research/diaprevent_research_paper.docx))
- **Methodology & Exact Commands:** [`docs/research/reproducibility_and_methodology_guide.md`](../research/reproducibility_and_methodology_guide.md)
- **Line-by-Line Evidence Ledger:** [`reports/phase5_12_research_evidence_ledger.md`](../../reports/phase5_12_research_evidence_ledger.md)
- **Release & Acceptance Reports:** [`phase6_6_production_deployment.md`](../../reports/phase6_6_production_deployment.md), [`phase6_7_production_acceptance.md`](../../reports/phase6_7_production_acceptance.md)

---

## 19. Future Work

1. Prospective longitudinal evaluation against clinical `HbA1c` / fasting plasma glucose diabetes onset rather than cross-sectional BRFSS self-reports.
2. Quantitative wearable activity and dietary intake features to replace coarse binary survey items (`Fruits`, `Veggies`, `PhysActivity`).
3. Implementing Alembic stage `002_secondary_tracking` (biomarker logs, verified OCR report extraction workflow) and shared Redis rate limiting if horizontally scaling beyond a single Render Free worker.
4. External demographic fairness/calibration validation across non-U.S. and diverse clinical populations, followed by formal regulatory/ethics review prior to any non-research deployment.
