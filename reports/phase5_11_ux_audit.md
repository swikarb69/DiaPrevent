# DiaPrevent Phase 5.11 — Stage 5.11.1: UX Audit & Baseline Assessment

**Date:** 2026-12-20  
**Repository:** `D:\00. GITHUB\DiaPrevent` (`main`)  
**Baseline Commit:** `daa927053e85f930196216ddfe8a2b89d6eb2801` (matches `origin/main`, clean working tree)  
**Pre-Implementation Research Integrity Checksums:**
- `data/raw/diabetes_health_indicators.csv` SHA-256: `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`
- `artifacts/bundle/model.joblib` SHA-256: `6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF`

---

## 1. Inspected Scope

Reviewed every frontend source, style, routing, API client, and test file (`frontend/index.html`, `frontend/tailwind.config.js`, `frontend/src/index.css`, `frontend/src/App.tsx`, `frontend/src/api/client.ts`, `frontend/src/context/AuthContext.tsx`, `frontend/src/types/api.ts`, `frontend/src/components/{Layout,PathwayBanner,ResultCard}.tsx`, `frontend/src/pages/{AuthPage,DashboardPage,AssessmentWizardPage,AssessmentDetailPage,CoachPage,SettingsPage}.tsx`, `frontend/src/test/App.test.tsx`, `frontend/e2e/mvp.spec.ts`) alongside Phase 5.8–5.10 verification reports.

---

## 2. Existing Strengths

1. **Strong Scientific & Safety Architecture:** Strictly separates ML inference from LLM educational coaching; hides raw probabilities from UI; presents combined prediabetes/diabetes class definitions, non-reassurance notices, calibration context, and interventional log-odds SHAP drivers clearly in [ResultCard.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/components/ResultCard.tsx).
2. **Privacy-First Auth & Unchecked Consents:** Access tokens stay strictly in JS memory (`AuthContext`), registration checkboxes start unchecked, and all 5 cohorts enforce server-driven eligibility via [PathwayBanner.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/components/PathwayBanner.tsx).
3. **Mobile Header Nav Labels:** Phase 5.9 fixed missing `aria-label` attributes on icon-only mobile nav links and `Sign Out`.

---

## 3. Identified Findings & Priorities

**Critical:** `0` found.

### High Priority

1. **UX-H1 — Assessment Wizard Number Input & Step/Review Friction ([AssessmentWizardPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/AssessmentWizardPage.tsx))**
   - Clearing a numeric field (`BMI`, `MentHlth`, `PhysHlth`) evaluates `Math.trunc(Number(""))` -> `0`, causing cursor jumps and silently snapping empty inputs to `0` while typing instead of enforcing explicit range validation messages.
   - All 21 survey items render as one long wall of controls without domain progress navigation, brief rationale on why lifestyle/health/demographic context is used, or a clean visual distinction between pre-filled defaults and reviewed values.
2. **UX-H2 — Stuck Network Error States & Missing Safe Retry Actions ([DashboardPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/DashboardPage.tsx), [AssessmentDetailPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/AssessmentDetailPage.tsx), [AssessmentWizardPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/AssessmentWizardPage.tsx), [CoachPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/CoachPage.tsx))**
   - Failed GET fetches render a static error alert without a retry button, stranding users until a manual browser reload (which also consumes an `/auth/refresh` rate-limit slot).
   - Coach thread failures (`503 LLM_UNAVAILABLE` or network loss) lack a one-click retry action for the unsent prompt, lack message-thread loading indicators when switching conversations, and offer no starter prompt chips on empty threads.
3. **UX-H3 — Dashboard History Truncation & Raw Enum Codes ([DashboardPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/DashboardPage.tsx), [ResultCard.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/components/ResultCard.tsx), [AssessmentDetailPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/AssessmentDetailPage.tsx))**
   - Dashboard shows only the recent subset without calling the existing `GET /api/v1/assessments` pagination endpoint (`"Show more assessments"` when `total_assessments > recent_assessments.length`).
   - Raw snake_case enum tokens (`adult_assessment`, `below_research_operating_points`, numeric `GenHlth: 3` / `Age: 7`) appear prominently instead of readable badges paired with optional technical metadata.
4. **UX-H4 — Accessibility Landmarks, Live Regions, Focus Visibility & Mobile Touch Targets ([Layout.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/components/Layout.tsx), [index.css](file:///d:/00. GITHUB/DiaPrevent/frontend/src/index.css), [SettingsPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/SettingsPage.tsx))**
   - Missing `"Skip to main content"` link and explicit `#main-content` target.
   - Missing consistent `:focus-visible` outline utility and `@media (prefers-reduced-motion: reduce)` CSS support.
   - Mobile `360px` top-bar icon buttons (`px-2.5 py-2`) are tight (~`36×36px`) around nav icons + Sign Out; increasing touch ergonomics (`min-h-[40px] sm:min-h-[44px]` / cleaner compact mobile spacing) prevents cramped `360×800` header wrap/tap errors.
   - Success notifications (`statusMsg` on `SettingsPage`) lack `role="status"` / `aria-live="polite"`.
5. **UX-H5 — Destructive Action Confirmation & Consent Feedback ([SettingsPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/SettingsPage.tsx))**
   - Account deletion submits immediately on password entry without an explicit checkbox acknowledgment of irreversible deletion; consent `Accept`/`Revoke` buttons lack a busy/disabled state while persisting, allowing accidental duplicate requests.

### Medium Priority

1. **UX-M1 — Visual Surface & Page Header Rhythm ([index.css](file:///d:/00. GITHUB/DiaPrevent/frontend/src/index.css), pages):** Consolidate shared UI primitives (`PageHeader`, `StateNotice`, `LoadingSkeleton`, consistent button/input classes) so all routes share one cohesive health-literacy visual language without noisy gradients or heavy shadows.
2. **UX-M2 — Auth Tab Semantics, Password Visibility Toggle & Requirement Clues ([AuthPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/AuthPage.tsx)):** Add proper `role="tablist"` / `role="tab"` / `aria-selected`, optional show/hide password toggle (`aria-label`), `aria-invalid` linkage on errors, and clear password policy helper text.
3. **UX-M3 — Unused Backend Profile Survey Defaults in Settings ([SettingsPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/SettingsPage.tsx)):** Expose optional `age_bracket_default` (1–13) and `sex_default` (0/1), already supported by `PATCH /api/v1/profile`, so returning adults save survey time without synthetic assumptions.
4. **UX-M4 — Saved Input Snapshot Human Labels ([AssessmentDetailPage.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/pages/AssessmentDetailPage.tsx)):** Map `Age` bracket codes and `GenHlth` levels cleanly when displaying saved input snapshots, plus show recorded height/weight when captured.

### Low Priority

1. **UX-L1 — Friendly Rate-Limit Countdown Hint:** Surface `retry_after_sec` when the API returns `429 RATE_LIMITED`.
2. **UX-L2 — Footer Clarity ([Layout.tsx](file:///d:/00. GITHUB/DiaPrevent/frontend/src/components/Layout.tsx)):** Add quick contextual links (`Dashboard`, `Profile & Privacy`, concise research-scope note).

---

## 4. Implementation Sequence (Stages 5.11.2 – 5.11.10)

1. **Stage 5.11.2 + 5.11.3:** Introduce reusable design primitives (`index.css`, `src/components/ui.tsx`), polish `Layout` (skip link, responsive `360px`–`1440px` nav, active states), polish `AuthPage` & `DashboardPage` (real paginated history via `GET /assessments`, retryable error states, readable pathway badges).
2. **Stage 5.11.4 + 5.11.5:** Polish `AssessmentWizardPage` (safe string-backed numeric validation, domain step jump pills & rationale, double-submit guard, review summary), `ResultCard` & `AssessmentDetailPage` (clean operating-point & SHAP layout, labeled snapshot), and `CoachPage` (mobile conversation drawer/selector, starter topic chips, thread loading skeleton, inline retry on failure).
3. **Stage 5.11.6 + 5.11.7 + 5.11.8:** Polish `SettingsPage` (expose `age_bracket_default`/`sex_default`, `aria-live="polite"` feedback, consent busy guards, explicit two-part deletion confirmation), verify all breakpoints (`360×800`, `390×844`, `768×1024`, `1280×800`, `1440×900`) and keyboard/reduced-motion accessibility.
4. **Stage 5.11.9 + 5.11.10:** Expand Playwright E2E + Vitest tests to cover all polished user journeys, invalid inputs, duplicate-submit prevention, retries, and responsive viewports; run full backend/research/frontend/Docker validation suite and finalize reports.

---

## 5. Explicitly Deferred Work

- Adding new clinical modules, lab PDF/OCR parsing, clinician portals, or additional LLM providers (outside Stage 3 scope control).
- Multi-worker Redis rate limiter, trusted-proxy `X-Forwarded-For` configuration, external HTTPS TLS termination, live external LLM verification, and `react-router-dom` v7 major upgrade (deferred infrastructure/maintenance items from Phase 5.10).
