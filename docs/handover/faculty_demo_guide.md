# DiaPrevent — Faculty Demonstration Guide (Public Deployment)

- **Document:** `docs/handover/faculty_demo_guide.md`
- **Production Frontend:** `https://diaprevent-web.onrender.com`
- **Production Backend:** `https://diaprevent-api.onrender.com`
- **Target Duration:** `10–12 minutes`
- **Safety Rule:** Always use **synthetic disposable test data** (e.g., `@example.edu`). **Never enter real personal or patient health information during live evaluation.**

---

## 1. Pre-Presentation Preparation (`2 Minutes Before Demo`)

1. **Wake Up Render Free Backend:**
   Open `https://diaprevent-web.onrender.com/health/ready` in a browser tab ~60 seconds before presenting.
   - Render Free spins down idle backend containers after 15 minutes; waking `/health/ready` loads `/app/bundle` (`XGBoost Primary C` + SHAP background), opens the Neon pool, and ensures `"database": "available"` and `"ml_inference": "available"` (`HTTP 200`).
2. **Verify Browser Tab Cleanliness:**
   Open `https://diaprevent-web.onrender.com` in an incognito/clean window (`DevTools -> Application` optional to show `localStorage` and `sessionStorage` hold zero tokens).

---

## 2. Step-by-Step Live Demonstration Sequence

### Step 1 — Project & Scientific Purpose (`0:00 – 1:30`)
- Present `https://diaprevent-web.onrender.com/auth` and highlight the **Important Scientific Boundaries** panel.
- Explain DiaPrevent's core question: *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"*
- Emphasize that the underlying dataset is **cross-sectional adult CDC BRFSS 2014 data (`253,680` rows, `13.93%` positive where `1` combines prediabetes and diabetes)** — so DiaPrevent is an **academic risk-literacy & research platform**, not a diagnostic tool or future-onset predictor.

### Step 2 — Account Registration & Explicit Unchecked Consents (`1:30 – 3:00`)
- Click **Create Account**. Point out:
  - Password policy (`12–128` characters, Argon2id hashed server-side).
  - Mandatory **18+ Age Cohort** attestation and **Current Diabetes Care Status** selector (explaining why `<18`, `unsure`, `prediabetes`, and `diagnosed_*` route away from the ML model with `HTTP 403`).
  - All three consent checkboxes (**Privacy Policy**, **Research ML Disclaimer**, **AI Health Coach Disclaimer**) are **unchecked by default** — zero dark-pattern pre-selection.
- Register a synthetic evaluator account:
  - **Email:** `demo.faculty.<digits>@example.edu` (use unique digits)
  - **Display Name:** `Faculty Demo`
  - **Password:** `FacultyDemo!2026`
  - **Cohort:** `Adult (18+)` + `No known diabetes or prediabetes diagnosis`
  - Check all three consents and submit.

### Step 3 — Dashboard & Assessment Wizard (`3:00 – 5:30`)
- On **Dashboard**, point out the explicit empty state (`Completed Assessments: 0`), active pathway badge (`Adult Experimental Assessment`), and absence of synthetic placeholder scores.
- Click **New 21-Item Research Assessment** (`/assessment/new`), explain the 3 feature domains (`Lifestyle L=5`, `Health H=12`, `Demographics D=4`), and test the **BMI Helper** (e.g., `175 cm` / `92 kg` → `BMI = 30`).
- Fill a contrasting higher-alignment synthetic profile (`HighBP = Yes`, `HighChol = Yes`, `GenHlth = 4 [Fair]`, `Age = 10 [65–69]`, `PhysActivity = No`, `BMI = 30`) and submit.

### Step 4 — Qualified ResultCard, Operating Points & SHAP (`5:30 – 7:30`)
- Walk through the rendered **ResultCard**:
  - Point out why **raw `predicted_probability` % is suppressed**, displaying instead a qualified tier anchored to validation-frozen operating points (**Screening `τ_screen = 0.16`**, **Balanced F1 `τ_F1 = 0.23`**).
  - Highlight the **Combined Target Meaning**, **Calibration & Precision Context** (`~32.4%` PPV at `0.16` / `~38.0%` PPV at `0.23`), and **Non-Reassurance Notice** (`1,322` of `5,291` positive test cases fell below `0.16` in Phase 3).
  - Show **Top Local Survey Feature Contributions (SHAP)** on the `log_odds_raw` scale (baseline `-2.6948`), noting that SHAP measures statistical model reliance rather than biological causation.

### Step 5 — History & Safe AI Health Coach (`7:30 – 9:30`)
- Return to **Dashboard** to verify persistent Neon storage (`Completed Assessments: 1`) and click **Discuss Results with Coach** (`/coach`).
- Send one safe educational prompt (e.g., *"What standard blood tests help evaluate blood sugar?"*): show the grounded Gemini `gemini-3.5-flash-lite` response citing CDC/NIDDK/ADA guidance without leaking personal identifiers or mutating the saved assessment.
- Demonstrate the **deterministic emergency pre-filter**: send `"I am having sudden crushing chest pain and shortness of breath."` and show immediate `911`/urgent-care guidance returned **without calling Gemini**.

### Step 6 — Privacy Ledger, Export & Account Deletion (`9:30 – 10:30`)
- Open **Profile & Privacy** (`/settings`). Show the append-only **Consent Audit Ledger** and click **Download Privacy Export** (inspecting JSON with zero password/token hashes).
- Clean up the demo account cleanly via **Irreversible Account Deletion** (`FacultyDemo!2026` + confirmation checkbox) confirming clean redirect back to `/auth`.

### Step 7 — Dataset, Model & Cloud Architecture Summary (`10:30 – 12:00`)
- Summarize `XGBoost Primary C` (`PR-AUC 0.4383`, `ROC-AUC 0.8311`, `Brier 0.0966`, `Slope 0.9973`, `Quantile ECE 0.0041`, `n = 37,867`), Dual-Control splitting, and the `₹0/month` Render Static + Docker + Neon PostgreSQL + GitHub Release (`v1.0.0-model-bundle` SHA-256 verified) deployment stack (optionally referencing [`DiaPrevent_Project_Presentation.pptx`](DiaPrevent_Project_Presentation.pptx)).

---

## 3. Live Contingency & Backup Plan

| Incident During Presentation | Immediate Recovery Action |
|---|---|
| **Render Free Cold Start (~30–60s spinner on first login/health call)** | Briefly display `/health/ready` loading status while explaining fail-closed SHA-256 bundle download from `v1.0.0-model-bundle`; retry once after 30s. |
| **Gemini Free-Tier `429` Quota Exhausted (`503 LLM_UNAVAILABLE` in UI)** | Highlight the fail-closed UI error banner (zero fabricated advice stored) AND trigger the deterministic **emergency short-circuit** prompt (`"chest pain"`), which works offline/quota-free. |
| **Campus Wi-Fi / External Cloud Network Outage** | Run the verified local stack from repository root (`alembic upgrade head` + `uvicorn app.main:app --port 8000` + `npm --prefix frontend run dev`) following [`demo_guide.md`](demo_guide.md), or walk through verified screenshots/reports in [`phase6_7_production_acceptance.md`](../../reports/phase6_7_production_acceptance.md) and [`DiaPrevent_Project_Presentation.pptx`](DiaPrevent_Project_Presentation.pptx). |
