# DiaPrevent — Live Demonstration & Faculty Walkthrough Guide

- **Document:** `docs/handover/demo_guide.md`
- **Audience:** Faculty evaluators, capstone reviewers, and repository maintainers
- **Target Duration:** `8–12 minutes` (end-to-end live local MVP walkthrough)
- **Scope Notice:** Uses genuine local application behavior against synthetic test user inputs (`http://127.0.0.1:5173` / `127.0.0.1:8000` or Docker Compose `127.0.0.1:8080`). Never enter real personal or patient data during demonstrations.

---

## 1. Prerequisites & Pre-Demo Setup (`3 minutes before evaluation`)

1. Ensure `.venv` has both `requirements.txt` and `backend/requirements.txt` installed, and `frontend/node_modules` is installed (`npm --prefix frontend install`).
2. Verify the frozen research bundle (`XGBoost Primary C`, SHA-256 `6C96570E...76EAAEF`):
   ```powershell
   .\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py --verify-only
   ```
   *(If `artifacts/bundle/` is absent on a fresh clone, run Phases 1–3 reproduction first or run `.\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py`.)*
3. Configure `backend/.env` from `backend/.env.example` for a clean local demo:
   - `APP_ENV=development`
   - `DATABASE_URL=sqlite:///./diaprevent_demo.db` *(or a disposable local PostgreSQL URL)*
   - `MODEL_BUNDLE_DIR=../artifacts/bundle`
   - `LLM_PROVIDER=none` *(demonstrates fail-closed safety + pre-LLM emergency triage; optionally configure local `LLM_PROVIDER=openai`/`gemini`/`ollama` with your own local key if showcasing live natural-language replies)*
4. Initialize database schema & start services:
   ```powershell
   # Terminal 1 — Apply migrations and start FastAPI backend
   cd backend
   ..\.venv\Scripts\python.exe -m alembic upgrade head
   ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

   # Terminal 2 — Start React + Vite frontend
   cd frontend
   npm run dev
   ```
5. Verify readiness in browser or terminal before the demo begins:
   `http://127.0.0.1:8000/health/ready` should return `200 OK` with `"database": "available"` and `"ml_inference": "available"`.

---

## 2. Recommended `8–12 Minute` Live Demonstration Sequence

### Step 1 — System Framing & Health Probe (`0:00 – 1:00`)
- Open `http://127.0.0.1:5173`.
- Briefly explain that DiaPrevent translates a cross-sectional UCI BRFSS (`n = 253,680`) research benchmark into an **adult-only educational and risk-awareness platform**, never a clinical diagnosis or future-onset predictor.
- Point out `/health/ready` confirming fail-closed SHA-256 verification of the locked `XGBoost Primary C` model.

### Step 2 — Registration, Unchecked Consents & In-Memory Auth (`1:00 – 2:30`)
- Navigate to **Register**. Show that:
  - Password requires `12–128` characters (Argon2id hashed server-side).
  - **Adult age attestation (`18+`)**, **Care Status** (`none` / `unsure` / `prediabetes` / diagnosed), and **all consent checkboxes start unchecked** (`privacy_policy`, `research_ml_disclaimer`, `ai_coach_disclaimer`).
- Register a synthetic adult user (`demo_adult@example.com`) affirming `18+`, `"No known diabetes or prediabetes"`, and accepting `privacy_policy` + `research_ml_disclaimer` (leave `ai_coach_disclaimer` checked or toggle it later in Settings to demonstrate runtime consent gating).
- Note that browser DevTools `localStorage` and `sessionStorage` contain **zero** auth tokens (access JWT lives solely in React memory; session reload uses `HttpOnly; SameSite=Lax` cookie refresh).

### Step 3 — Dashboard & Pathway Gating (`2:30 – 3:30`)
- Show the **Dashboard** displaying:
  - Resolved cohort pathway (`adult_assessment` eligible banner).
  - Empty assessment history state (`Assessment count: 0`).
- *(Quick Cohort Gate Proof, 30 sec):* Optionally change care status to `'unsure'` or register a second synthetic `'prediabetes'` / `'under_18'` demo account to show the UI routing to educational/clarification guidance while the backend blocks `POST /api/v1/assessments` with `HTTP 403`. Switch back to the eligible adult account.

### Step 4 — 21-Item BRFSS Intake Wizard (`3:30 – 5:30`)
- Open **New Assessment**. Walk evaluators through the exact `21` predictors grouped by `Lifestyle (5)`, `Health Indicators (12)`, and `Demographics (4)`:
  - Show the built-in height/weight integer **BMI calculator** (e.g., `175 cm`, `92 kg` $\to$ `BMI = 30`).
  - Enter a realistic high-risk profile (e.g., `GenHlth = 4 [Fair]`, `HighBP = Yes`, `HighChol = Yes`, `Age = 10 [65–69]`, `PhysActivity = No`, `Income = 4`) and submit.

### Step 5 — Qualified Result Interpretation & SHAP Factors (`5:30 – 7:30`)
- Show the **Assessment Result** page:
  - Emphasize that DiaPrevent **intentionally suppresses raw `predicted_probability` percentages** and instead presents a **qualified categorical tier** tied to frozen validation operating points ($\tau^*_{\text{screen}} = 0.16$, $\tau^*_{\text{F1}} = 0.23$).
  - Read aloud the persistent disclosures: `Diabetes_binary = 1` combines **prediabetes and diabetes**, results do not predict future onset, and lower-tier results do **not** rule out undiagnosed dysglycemia (**non-reassurance guardrail**).
  - Inspect the **SHAP Factor Drivers** card showing positive and negative log-odds directional factors (`GenHlth`, `BMI`, `HighBP`, `Age`) as model associations rather than causal factors.

### Step 6 — Safe AI Health Coach (`7:30 – 9:30`)
- Open **AI Coach**, create a thread linked to the completed assessment, and demonstrate two distinct safety behaviors:
  1. **Starter Educational Prompt / Normal Message:** Click a starter prompt (e.g., *"How can I talk to a clinician about screening?"*). With `LLM_PROVIDER=none`, show clean fail-closed handling (`503 LLM_UNAVAILABLE`) or, if a local key is active, show grounded CDC/NIDDK/ADA/WHO citations plus the persistent non-diagnostic banner.
  2. **Deterministic Pre-LLM Emergency Filter:** Enter `"I am having crushing chest pain and shortness of breath"`. Observe immediate deterministic emergency-services guidance **without** calling any LLM.

### Step 7 — Dashboard History, Settings, Privacy Export & Account Deletion (`9:30 – 11:00`)
- Return to **Dashboard** to show assessment count (`1`) and clickable history entry loading `AssessmentDetailPage`.
- Open **Settings**:
  - Toggle `ai_coach_disclaimer` consent to demonstrate the append-only consent ledger.
  - Click **Download Privacy Export** to show JSON export containing user data and assessments with **zero** password hashes or token secrets.
  - Click **Delete Account**, check the mandatory acknowledgment box, enter password, and confirm hard cascading deletion (`204 No Content`) returning cleanly to Login.

---

## 3. Quick Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `/health/ready` returns `503` (`ml_inference: unavailable`) | Missing or corrupted `artifacts/bundle/` or wrong `MODEL_BUNDLE_DIR` | Run `.\.venv\Scripts\python.exe scripts/bootstrap_model_bundle.py --verify-only`; ensure `MODEL_BUNDLE_DIR=../artifacts/bundle` in `backend/.env`. |
| Port `8000` already in use (`WinError 10048`) | Another host process/container binds `:8000` | Start backend on `:8010` (`--port 8010`) and run Vite with `$env:VITE_PROXY_TARGET="http://127.0.0.1:8010"; npm run dev`. |
| Refresh cookie fails in local browser | Accessing backend via `127.0.0.1` while frontend opened on `localhost` | Open UI exclusively via `http://127.0.0.1:5173` (or `http://127.0.0.1:8080` in Compose) so `SameSite=Lax` cookie and `CORS_ALLOWED_ORIGINS` match. |
| AI Coach returns `503 LLM_UNAVAILABLE` | Expected safe default (`LLM_PROVIDER=none`) | Expected behavior unless you set local `LLM_PROVIDER`, `LLM_MODEL`, and `LLM_API_KEY` in `backend/.env`. |
