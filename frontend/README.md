# DiaPrevent Frontend (React 18 + TypeScript + Vite + Tailwind CSS)

Interactive Core MVP client for **DiaPrevent**, integrated directly with the FastAPI backend (`/api/v1/*`) and built strictly around Phase 4 scientific, privacy, and medical-safety boundaries.

## Key Implemented Capabilities

- **In-Memory Auth & Cookie Refresh (`src/context/AuthContext.tsx`):** Short-lived Bearer access tokens remain strictly in React memory (never persisted to `localStorage`/`sessionStorage`), while `HttpOnly` refresh cookies restore sessions across reloads.
- **Explicit Consent Onboarding (`src/pages/AuthPage.tsx`):** Unchecked-by-default `privacy_policy` (required), `research_ml_disclaimer`, and `ai_coach_disclaimer` controls with zero auto-granting.
- **Cohort Pathway Routing (`src/components/PathwayBanner.tsx`, `src/pages/DashboardPage.tsx`):** Distinguishes eligible `18+` adults (`adult_assessment`) from youth (`pediatric_blocked`), `'unsure'` (`status_clarification_educational`), `'prediabetes'` (`prediabetes_support`), and diagnosed (`diagnosed_support`) educational pathways.
- **21-Item BRFSS Research Wizard & Qualified Output (`src/pages/AssessmentWizardPage.tsx`, `src/components/ResultCard.tsx`):** Ordered schema intake, height/weight integer BMI calculator, qualified operating-point bands (`tau_screen = 0.16`, `tau_f1 = 0.23`), mandatory non-reassurance/combined-class disclosures, and log-odds SHAP factor charts without displaying fake personal risk percentages.
- **Grounded AI Health Coach (`src/pages/CoachPage.tsx`):** Enforces explicit coach consent, displays emergency triage banners, links retrieved CDC/NIDDK/ADA/WHO citations, and enforces persistent educational disclaimers.
- **Privacy Controls (`src/pages/SettingsPage.tsx`):** Profile/care-status editing, append-only consent toggle/audit ledger, JSON privacy export download, and password-confirmed account deletion.

## Local Development & Verification

```powershell
# Run inside frontend/
npm install
npm test
npm run build
npm run dev
```

When running Vite (`http://127.0.0.1:5173`), `/api` and `/health` proxy cleanly to the local FastAPI backend at `http://127.0.0.1:8000` (see `vite.config.ts`).
