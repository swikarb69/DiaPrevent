# DiaPrevent — Phase 6.8 Final Project Handover & Closure Report

- **Document:** `reports/phase6_8_final_project_handover.md`
- **Phase:** Phase 6.8 — Final Project Handover & Closure *(Final Roadmap Phase)*
- **Date:** 2026-12-21
- **Starting Git Baseline:** `c6451dbe3c830796560c5f2d682b62e188e53605` (`main`)
- **Commit Target:** Created in final atomic closure commit (`docs: complete final DiaPrevent project handover`)
- **Overall Project Readiness Classification:** **`READY`** *(Research, full-stack MVP, security hardening, and ₹0/month public deployment verified and documented for faculty evaluation)*

---

## 1. Files Created in Phase 6.8

| Deliverable | Path | Purpose |
|---|---|---|
| **Final Project Handover Report** | [`docs/handover/final_project_handover.md`](../docs/handover/final_project_handover.md) | 19-section comprehensive synthesis of research, software architecture, cloud deployment, security, test evidence, and reproduction |
| **Faculty Demonstration Guide** | [`docs/handover/faculty_demo_guide.md`](../docs/handover/faculty_demo_guide.md) | Live 10–12 minute public deployment walkthrough using synthetic accounts + contingency recovery matrix |
| **Final Viva Questions & Answers** | [`docs/handover/final_viva_questions.md`](../docs/handover/final_viva_questions.md) | `48` technical Q&As spanning BRFSS dataset, Dual-Control splits, PR-AUC/ROC-AUC, calibration, SHAP, FastAPI/React/Neon/Render, and ethics |
| **Final System Architecture** | [`docs/handover/final_system_architecture.md`](../docs/handover/final_system_architecture.md) | Complete component, proxy request flow, auth session rotation, ML inference, AI Coach safety, DB, bundle bootstrap, and deployment Mermaid diagrams |
| **Phase 6.8 Closure Report** | `reports/phase6_8_final_project_handover.md` | Final baseline, integrity, security, regression, and handover ledger *(this report)* |

*(Phase 5.13 handover assets — [`demo_guide.md`](../docs/handover/demo_guide.md), [`viva_questions_and_answers.md`](../docs/handover/viva_questions_and_answers.md), [`final_handover_checklist.md`](../docs/handover/final_handover_checklist.md), and [`DiaPrevent_Project_Presentation.pptx`](../docs/handover/DiaPrevent_Project_Presentation.pptx) — remain preserved intact alongside the new live-cloud Phase 6.8 suite.)*

---

## 2. Research Integrity Audit

Cross-checked against [`docs/research/diaprevent_research_paper.md`](../docs/research/diaprevent_research_paper.md), [`reports/phase5_12_research_evidence_ledger.md`](phase5_12_research_evidence_ledger.md), and live runtime verification:
- **Authoritative Primary Test Metrics Preserved (`XGBoost Primary C`, `n = 37,867`):**
  - `PR-AUC`: **`0.4383 [0.4263, 0.4503]`**
  - `ROC-AUC`: **`0.8311 [0.8257, 0.8364]`**
  - `Brier score`: **`0.0966`** (`0.096558`)
  - `Calibration slope`: **`0.9973`**
  - `Quantile ECE`: **`0.0041`** (`0.004121`)
  - `Screening threshold`: **`0.16`** | `F1 threshold`: **`0.23`**
- **Immutable File Checksums Preserved:**
  - `data/raw/diabetes_health_indicators.csv`: `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`
  - `artifacts/bundle/model.joblib`: `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`
  - `artifacts/bundle/run_summary.json`: `ABE4ABDA2EBCBC2F0C9554836BAE95AE50FB077A49A223E19F88DB2D62229565`
- **Preserved Scientific & Medical Guardrails:** Cross-sectional adult BRFSS survey framing, combined prediabetes/diabetes positive target (`Diabetes_binary = 1`), zero future-onset or clinical-diagnosis claims, non-causal SHAP interpretation, non-clinical operating points, and strict academic educational framing verified across documentation and UI.

---

## 3. Security & Deployment Hygiene Audit

- **Tracked Sensitive / Env / DB Files (`git ls-files "*.env*" "*secret*" "*.db*" "*.sqlite*"`):** Only safe placeholder templates tracked (`.env.compose.example`, `backend/.env.example`, `frontend/.env.example`). Zero secrets, credentials, `.db`/`.sqlite` files, or `.env.render` (`ENV_RENDER_EXISTS = False`) exist in Git tracking or disk.
- **Documentation Links (`BROKEN_LINKS: []`):** All relative Markdown links across all four Phase 6.8 `docs/handover/*.md` documents resolved cleanly.
- **Truthful Scope & Deployment References:**
  - Frontend Production URL: `https://diaprevent-web.onrender.com` (`Render Static Site — Free`)
  - Backend Production URL: `https://diaprevent-api.onrender.com` (`Render Web Service — Free`)
  - Public Model Bundle Release: `https://github.com/swikarb69/DiaPrevent/releases/tag/v1.0.0-model-bundle` (`SHA-256: C3070D6E287555BBAA1C68BCBEC95E7CEF82462448F985466FF1D56E7B2A0A76`)
  - Database: Neon Free (`delicate-term-83448754` / `production`, `001_mvp_core (head)`)
  - Total Monthly Cost: **`₹0 / $0`**
  - Explicitly preserved honest caveats: Phase 6.7 did **not** test outbound live SMTP reset delivery (verified in Phase 6.4; `/health/integrations` reports `smtp: available`), did **not** measure Render container RAM telemetry, and did **not** inspect Render control-plane APIs post-`.env.render` cleanup (verified in Phase 6.6).

---

## 4. Final Local Regression Verification

| Check | Result | Exact Details |
|---|---|---|
| `pytest tests/ backend/tests -v` | **PASS** *(3 skipped)* | **`177 passed, 0 failed, 3 skipped`** in `101.43s` (`test_live_external_llm_provider_e2e` skipped when host `LLM_*` omitted; two PostgreSQL tests skipped when `DIAPREVENT_TEST_POSTGRES_URL` omitted) |
| `ruff check backend/app backend/tests backend/scripts backend/alembic/env.py scripts` | **PASS** | `All checks passed!` |
| `ruff format --check backend/app backend/tests backend/scripts backend/alembic/env.py scripts` | **PASS** | `75 files already formatted` |
| `mypy backend/app` | **PASS** | `Success: no issues found in 50 source files` |
| `npm --prefix frontend test` | **PASS** | **`7 passed`** (`App.test.tsx`) |
| `npm --prefix frontend run build` | **PASS** | Clean `tsc -b && vite build` (`275.95 kB` JS bundle) |
| `git ls-files "*.env*" "*secret*" "*.db*" "*.sqlite*"` | **PASS** | Placeholder `.env*.example` templates only |

---

## 5. Known Limitations & Closure Status

1. **Free-Tier Cold Starts & Process State:** `diaprevent-api` sleeps after 15 minutes of inactivity (~30–60s cold wake-up); single-worker `512 MB` RAM container resets in-memory rate limits on restart.
2. **External Free-Tier Quotas:** Gemini `gemini-3.5-flash-lite` free tier and Gmail App Password enforce RPM/daily caps.
3. **Clinical Boundary:** Exploratory adult survey model (`18+`, no known diagnosis) unsuitable for pediatric use, clinical screening, diagnosis, or treatment decisions.

**Closure Decision:** **`READY`** — All planned engineering, research, deployment, acceptance, and academic handover phases (Phases 1 through 6.8) are complete.
