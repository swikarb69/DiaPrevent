import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { PathwayBanner } from "../components/PathwayBanner";
import { ResultCard } from "../components/ResultCard";
import { SubmittedHealthSummary } from "../components/SubmittedHealthSummary";
import { AuthProvider } from "../context/AuthContext";
import { THEME_STORAGE_KEY, ThemeProvider } from "../context/ThemeContext";
import { AssessmentDetailPage } from "../pages/AssessmentDetailPage";
import { AssessmentWizardPage } from "../pages/AssessmentWizardPage";
import { CoachPage } from "../pages/CoachPage";
import { DashboardPage } from "../pages/DashboardPage";
import { SettingsPage } from "../pages/SettingsPage";
import type { AssessmentResult } from "../types/api";
import { BRFSS_21_FEATURES, getThresholdSummaryContent } from "../utils/brfssMetadata";

describe("DiaPrevent Frontend MVP", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.theme;
    delete document.documentElement.dataset.themePreference;
    document.documentElement.style.colorScheme = "";
    vi.restoreAllMocks();
  });

  it("renders unchecked consent boxes on registration and holds tokens only in memory", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({ error: { code: "UNAUTHORIZED", message: "No cookie" } }),
          { status: 401, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/auth/login")) {
        return new Response(
          JSON.stringify({
            user: {
              id: "user-1",
              email: "alex@example.edu",
              is_adult: true,
              diabetes_care_status: "none",
              pathway: "adult_assessment",
            },
            access_token: "in-memory-jwt-token",
            token_type: "bearer",
            expires_in_sec: 900,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/profile")) {
        return new Response(
          JSON.stringify({
            user_id: "user-1",
            email: "alex@example.edu",
            display_name: "Alex",
            is_adult: true,
            diabetes_care_status: "none",
            pathway: "adult_assessment",
            preferred_units: "metric",
            age_bracket_default: null,
            sex_default: null,
            onboarding_complete: true,
            consents: {
              privacy_policy: {
                consent_type: "privacy_policy",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
              research_ml_disclaimer: null,
              ai_coach_disclaimer: null,
            },
            eligibility: {
              pathway: "adult_assessment",
              eligible_for_research_ml: false,
              eligible_for_ai_coach: false,
              block_reason_code: "MISSING_REQUIRED_CONSENT",
              block_message: "Accept research ML disclaimer",
              missing_consents: ["research_ml_disclaimer"],
              pathway_guidance: "Eligible once consents are accepted.",
            },
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(
        JSON.stringify({
          pathway: "adult_assessment",
          diabetes_care_status: "none",
          is_adult: true,
          onboarding_complete: true,
          eligible_for_research_ml: false,
          eligible_for_ai_coach: false,
          total_assessments: 0,
          latest_assessment: null,
          recent_assessments: [],
          educational_notices: ["Experimental research notice."],
          secondary_extensions_enabled: false,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/auth"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByRole("button", { name: /^Sign In$/i }).length).toBeGreaterThanOrEqual(1);
    });

    // Switch to Create Account and verify zero consents are pre-checked
    await user.click(screen.getByRole("button", { name: /Create Account/i }));
    const checkboxes = screen.getAllByRole("checkbox");
    expect(checkboxes.length).toBe(3);
    checkboxes.forEach((box) => expect(box).not.toBeChecked());

    // Switch back to Sign In and verify access token stays out of browser storage
    await user.click(screen.getAllByRole("button", { name: /^Sign In$/i })[0]);
    await user.type(screen.getByLabelText(/Email Address/i), "alex@example.edu");
    await user.type(screen.getByLabelText(/Password/i), "StrongPassphrase!2026");
    const signInButtons = screen.getAllByRole("button", { name: /^Sign In$/i });
    await user.click(signInButtons[signInButtons.length - 1]);

    await waitFor(() => {
      expect(screen.getByText(/Welcome, Alex/i)).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenCalled();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("displays pathway-specific blocks for under-18 and unsure cohorts", () => {
    const { rerender } = render(
      <MemoryRouter>
        <PathwayBanner
          eligibility={{
            pathway: "pediatric_blocked",
            eligible_for_research_ml: false,
            eligible_for_ai_coach: true,
            block_reason_code: "PEDIATRIC_ASSESSMENT_BLOCKED",
            block_message: "Unavailable under 18",
            missing_consents: [],
            pathway_guidance: "Youth educational pathway active.",
          }}
        />
      </MemoryRouter>
    );
    expect(screen.getByText(/Youth & Guardian Educational Pathway/i)).toBeInTheDocument();
    expect(screen.getByText(/PEDIATRIC_ASSESSMENT_BLOCKED/i)).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <PathwayBanner
          eligibility={{
            pathway: "status_clarification_educational",
            eligible_for_research_ml: false,
            eligible_for_ai_coach: true,
            block_reason_code: "CARE_STATUS_CLARIFICATION_REQUIRED",
            block_message: "Unsure status",
            missing_consents: [],
            pathway_guidance: "Consult clinician for HbA1c test.",
          }}
        />
      </MemoryRouter>
    );
    expect(screen.getByText(/Status Clarification Pathway/i)).toBeInTheDocument();
  });

  it("renders qualified ResultCard with SHAP drivers and no raw probability percentage", () => {
    const sampleResult: AssessmentResult = {
      model_family: "xgboost",
      config_id: "xgb_d5_lr0.05_unweighted",
      experiment_id: "C",
      protocol_version: "phase3_v1",
      artifact_sha256: "6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF",
      research_model_output: 0.1845,
      result_tier: "research_screening_band",
      result_tier_label: "Meets Research Screening Operating Point",
      meets_screening_operating_point: true,
      meets_f1_operating_point: false,
      research_operating_points: {
        tau_screen: 0.16,
        tau_f1: 0.23,
        classification_note: "Research operating points only.",
      },
      combined_class_explanation: "Positive labels combine prediabetes and diabetes.",
      non_reassurance_notice: "Below operating point does not rule out diabetes.",
      calibration_and_uncertainty_note: "Cross-sectional BRFSS 2014 (~32.4% PPV at tau_screen).",
      shap_explanation: {
        output_scale: "log_odds_raw",
        base_value: -2.6948,
        top_positive_factors: [{ feature: "HighBP", domain_group: "H", shap_value: 0.341 }],
        top_negative_factors: [{ feature: "HighChol", domain_group: "H", shap_value: -0.195 }],
        caveat: "Statistical weights only, not causation.",
      },
      disclaimer: "Experimental research output only — not a personal diabetes-risk score.",
    };

    const { container } = render(<ResultCard result={sampleResult} />);
    expect(screen.getByText("Meets Research Screening Operating Point")).toBeInTheDocument();
    expect(screen.getByText(/HighBP/)).toBeInTheDocument();
    expect(screen.getByText(/HighChol/)).toBeInTheDocument();
    expect(screen.getByText(/Below operating point does not rule out diabetes/i)).toBeInTheDocument();
    expect(container.textContent).not.toContain("predicted_probability");
  });

  it("supports metric and imperial BMI calculation inside AssessmentWizardPage", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({
            user: {
              id: "user-2",
              email: "bmi@example.edu",
              is_adult: true,
              diabetes_care_status: "none",
              pathway: "adult_assessment",
            },
            access_token: "tok-bmi",
            token_type: "bearer",
            expires_in_sec: 900,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/profile")) {
        return new Response(
          JSON.stringify({
            user_id: "user-2",
            email: "bmi@example.edu",
            display_name: "BMI Tester",
            is_adult: true,
            diabetes_care_status: "none",
            pathway: "adult_assessment",
            preferred_units: "imperial",
            age_bracket_default: 6,
            sex_default: 1,
            onboarding_complete: true,
            consents: {
              privacy_policy: {
                consent_type: "privacy_policy",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
              research_ml_disclaimer: {
                consent_type: "research_ml_disclaimer",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
              ai_coach_disclaimer: null,
            },
            eligibility: {
              pathway: "adult_assessment",
              eligible_for_research_ml: true,
              eligible_for_ai_coach: false,
              block_reason_code: null,
              block_message: null,
              missing_consents: [],
              pathway_guidance: "Adult assessment active.",
            },
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(
        JSON.stringify({
          experiment_id: "C",
          model_family: "xgboost",
          config_id: "xgb_d5_lr0.05_unweighted",
          protocol_version: "phase3_v1",
          num_features: 1,
          features: [
            {
              order: 17,
              name: "BMI",
              domain_group: "H",
              value_type: "integer",
              min_value: 10,
              max_value: 100,
              label: "Body Mass Index (Whole Integer)",
              description: "Integer BMI.",
              choices: null,
            },
          ],
          limitations_summary: "Research only.",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <AuthProvider>
          <AssessmentWizardPage />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByLabelText(/Height \(ft\)/i)).toBeInTheDocument();
    });

    const lbsInput = screen.getByLabelText(/Weight \(lbs\)/i);
    await user.clear(lbsInput);
    await user.type(lbsInput, "200");
    await user.click(screen.getByRole("button", { name: /Compute Rounded BMI/i }));
    expect(screen.getByRole("button", { name: /Compute Rounded BMI \(31\)/i })).toBeInTheDocument();
  });

  it("enforces Coach consent prompt and renders emergency notice + citations in CoachPage", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({
            user: {
              id: "user-3",
              email: "coach@example.edu",
              is_adult: true,
              diabetes_care_status: "none",
              pathway: "adult_assessment",
            },
            access_token: "tok-coach",
            token_type: "bearer",
            expires_in_sec: 900,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/profile")) {
        return new Response(
          JSON.stringify({
            user_id: "user-3",
            email: "coach@example.edu",
            display_name: "Coach User",
            is_adult: true,
            diabetes_care_status: "none",
            pathway: "adult_assessment",
            preferred_units: "metric",
            age_bracket_default: null,
            sex_default: null,
            onboarding_complete: true,
            consents: {
              privacy_policy: {
                consent_type: "privacy_policy",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
              research_ml_disclaimer: null,
              ai_coach_disclaimer: {
                consent_type: "ai_coach_disclaimer",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
            },
            eligibility: {
              pathway: "adult_assessment",
              eligible_for_research_ml: false,
              eligible_for_ai_coach: true,
              block_reason_code: null,
              block_message: null,
              missing_consents: ["research_ml_disclaimer"],
              pathway_guidance: "Coach enabled.",
            },
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/coach/conversations")) {
        return new Response(
          JSON.stringify({
            items: [
              {
                id: "conv-1",
                assessment_id: null,
                pathway_mode: "adult_assessment",
                title: "Safety Check",
                created_at: "2026-12-17T00:00:00Z",
                updated_at: "2026-12-17T00:00:00Z",
              },
            ],
            total: 1,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(
        JSON.stringify({
          conversation: {
            id: "conv-1",
            assessment_id: null,
            pathway_mode: "adult_assessment",
            title: "Safety Check",
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          },
          messages: [
            {
              id: "msg-1",
              role: "assistant",
              content: "URGENT SAFETY NOTICE: Call 911 immediately.",
              citations: [
                {
                  source_id: "who_diabetes_fact_sheet",
                  title: "WHO Diabetes Key Facts",
                  url: "https://www.who.int/news-room/fact-sheets/detail/diabetes",
                },
              ],
              emergency_triggered: true,
              guardrail_flags: { stage: "pre_llm" },
              disclaimer: "Educational information only — not medical advice.",
              created_at: "2026-12-17T00:00:00Z",
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <CoachPage />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Urgent Safety Guidance Triggered/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("link", { name: /WHO Diabetes Key Facts/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Educational health question/i)).toBeInTheDocument();
  });

  it("recovers from transient dashboard error via Retry and enforces deletion confirmation in SettingsPage", async () => {
    let summaryAttempts = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({
            user: {
              id: "user-4",
              email: "retry@example.edu",
              is_adult: true,
              diabetes_care_status: "none",
              pathway: "adult_assessment",
            },
            access_token: "tok-retry",
            token_type: "bearer",
            expires_in_sec: 900,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/profile")) {
        return new Response(
          JSON.stringify({
            user_id: "user-4",
            email: "retry@example.edu",
            display_name: "Retry Tester",
            is_adult: true,
            diabetes_care_status: "none",
            pathway: "adult_assessment",
            preferred_units: "metric",
            age_bracket_default: 6,
            sex_default: 0,
            onboarding_complete: true,
            consents: {
              privacy_policy: {
                consent_type: "privacy_policy",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
              research_ml_disclaimer: null,
              ai_coach_disclaimer: null,
            },
            eligibility: {
              pathway: "adult_assessment",
              eligible_for_research_ml: false,
              eligible_for_ai_coach: false,
              block_reason_code: "MISSING_REQUIRED_CONSENT",
              block_message: "Consent needed",
              missing_consents: ["research_ml_disclaimer"],
              pathway_guidance: "Eligible once consented.",
            },
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/privacy/consents")) {
        return new Response(
          JSON.stringify({ latest: {}, history: [] }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/dashboard/summary")) {
        summaryAttempts += 1;
        if (summaryAttempts === 1) {
          return new Response(
            JSON.stringify({ error: { code: "TEMP_DOWN", message: "Temporary network blip" } }),
            { status: 503, headers: { "Content-Type": "application/json" } }
          );
        }
        return new Response(
          JSON.stringify({
            pathway: "adult_assessment",
            diabetes_care_status: "none",
            is_adult: true,
            onboarding_complete: true,
            eligible_for_research_ml: false,
            eligible_for_ai_coach: false,
            total_assessments: 0,
            latest_assessment: null,
            recent_assessments: [],
            educational_notices: ["Adult research boundary."],
            secondary_extensions_enabled: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response("{}", { status: 200 });
    });

    const user = userEvent.setup();
    const { unmount } = render(
      <MemoryRouter>
        <AuthProvider>
          <DashboardPage />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/Temporary network blip/i);
    });
    await user.click(screen.getByRole("button", { name: /Retry/i }));
    await waitFor(() => {
      expect(screen.getByText(/Welcome, Retry Tester/i)).toBeInTheDocument();
    });
    unmount();

    render(
      <MemoryRouter>
        <AuthProvider>
          <SettingsPage />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByLabelText(/Current Password Confirmation/i)).toBeInTheDocument();
    });
    const deleteBtn = screen.getByRole("button", { name: /Permanently Delete Account/i });
    expect(deleteBtn).toBeDisabled();
    await user.type(screen.getByLabelText(/Current Password Confirmation/i), "StrongPassphrase!2026");
    expect(deleteBtn).toBeDisabled();
    await user.click(screen.getByLabelText(/I understand this permanently deletes my account/i));
    expect(deleteBtn).toBeEnabled();
  });

  it("enforces protected route redirects, password-reset URL scrubbing, and SPA navigation on React Router v7", async () => {
    function LocationProbe() {
      const loc = useLocation();
      return <span data-testid="location-probe">{`${loc.pathname}${loc.search}`}</span>;
    }

    // 1. Unauthenticated protected route (/dashboard) redirects cleanly to /auth
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({ error: { code: "UNAUTHORIZED", message: "No cookie" } }),
          { status: 401, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response("{}", { status: 200 });
    });

    const { unmount: unmountUnauth } = render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AuthProvider>
          <LocationProbe />
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/auth");
    });
    unmountUnauth();

    // 2. Password reset link pre-fills reset token and scrubs sensitive query params immediately
    const { unmount: unmountReset } = render(
      <MemoryRouter initialEntries={["/auth?mode=reset&token=reset-token-demo-123456"]}>
        <AuthProvider>
          <LocationProbe />
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/auth");
      expect(screen.getByDisplayValue("reset-token-demo-123456")).toBeInTheDocument();
    });
    expect(screen.getByTestId("location-probe").textContent).not.toContain("reset-token-demo-123456");
    unmountReset();

    // 3. Authenticated multi-route navigation (Dashboard -> Profile & Privacy Settings via NavLink)
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({
            user: {
              id: "user-nav",
              email: "nav@example.edu",
              is_adult: true,
              diabetes_care_status: "none",
              pathway: "adult_assessment",
            },
            access_token: "tok-nav",
            token_type: "bearer",
            expires_in_sec: 900,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/profile")) {
        return new Response(
          JSON.stringify({
            user_id: "user-nav",
            email: "nav@example.edu",
            display_name: "Nav Tester",
            is_adult: true,
            diabetes_care_status: "none",
            pathway: "adult_assessment",
            preferred_units: "metric",
            age_bracket_default: 5,
            sex_default: 0,
            onboarding_complete: true,
            consents: {
              privacy_policy: {
                consent_type: "privacy_policy",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
              research_ml_disclaimer: null,
              ai_coach_disclaimer: null,
            },
            eligibility: {
              pathway: "adult_assessment",
              eligible_for_research_ml: false,
              eligible_for_ai_coach: false,
              block_reason_code: "MISSING_REQUIRED_CONSENT",
              block_message: "Consent needed",
              missing_consents: ["research_ml_disclaimer"],
              pathway_guidance: "Eligible once consented.",
            },
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/dashboard/summary")) {
        return new Response(
          JSON.stringify({
            pathway: "adult_assessment",
            diabetes_care_status: "none",
            is_adult: true,
            onboarding_complete: true,
            eligible_for_research_ml: false,
            eligible_for_ai_coach: false,
            total_assessments: 0,
            latest_assessment: null,
            recent_assessments: [],
            educational_notices: [],
            secondary_extensions_enabled: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/privacy/consents")) {
        return new Response(JSON.stringify({ latest: {}, history: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response("{}", { status: 200 });
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/unknown-route"]}>
        <AuthProvider>
          <LocationProbe />
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/dashboard");
      expect(screen.getByText(/Welcome, Nav Tester/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole("link", { name: /Profile & Privacy/i }));
    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/settings");
      expect(screen.getByLabelText(/Current Password Confirmation/i)).toBeInTheDocument();
    });
  });
});

describe("DiaPrevent Theme System", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.theme;
    delete document.documentElement.dataset.themePreference;
    document.documentElement.style.colorScheme = "";
    vi.restoreAllMocks();
  });

  it("supports Light, Dark, and System theme switching on unauthenticated AuthPage and persists preference", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      return new Response(
        JSON.stringify({ error: { code: "UNAUTHORIZED", message: "No cookie" } }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      );
    });

    const user = userEvent.setup();
    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={["/auth"]}>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </MemoryRouter>
      </ThemeProvider>
    );

    const darkBtn = await screen.findByRole("radio", { name: "Dark theme" });
    const lightBtn = screen.getByRole("radio", { name: "Light theme" });
    const systemBtn = screen.getByRole("radio", { name: "System theme" });

    expect(systemBtn).toHaveAttribute("aria-checked", "true");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();

    await user.click(darkBtn);
    expect(darkBtn).toHaveAttribute("aria-checked", "true");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");

    await user.click(lightBtn);
    expect(lightBtn).toHaveAttribute("aria-checked", "true");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
  });

  it("restores saved Dark theme on reload and syncs header and Settings controls", async () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "dark");

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({
            user: {
              id: "user-theme",
              email: "theme@example.edu",
              is_adult: true,
              diabetes_care_status: "none",
              pathway: "adult_assessment",
            },
            access_token: "fresh-token",
            token_type: "bearer",
            expires_in_sec: 900,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/profile")) {
        return new Response(
          JSON.stringify({
            user_id: "user-theme",
            email: "theme@example.edu",
            display_name: "Theme User",
            is_adult: true,
            diabetes_care_status: "none",
            pathway: "adult_assessment",
            preferred_units: "metric",
            age_bracket_default: null,
            sex_default: null,
            onboarding_complete: true,
            consents: {
              privacy_policy: {
                consent_type: "privacy_policy",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
            },
            eligibility: {
              pathway: "adult_assessment",
              eligible_for_research_ml: false,
              eligible_for_ai_coach: false,
              block_reason_code: "MISSING_RESEARCH_ML_CONSENT",
              block_message: "Consent needed.",
              pathway_guidance: "Guidance text",
            },
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/dashboard/summary")) {
        return new Response(
          JSON.stringify({
            pathway: "adult_assessment",
            diabetes_care_status: "none",
            is_adult: true,
            onboarding_complete: true,
            eligible_for_research_ml: false,
            eligible_for_ai_coach: false,
            total_assessments: 0,
            latest_assessment: null,
            recent_assessments: [],
            educational_notices: [],
            secondary_extensions_enabled: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/privacy/consents")) {
        return new Response(JSON.stringify({ latest: {}, history: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response("{}", { status: 200 });
    });

    const user = userEvent.setup();
    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={["/dashboard"]}>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </MemoryRouter>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Welcome, Theme User/i)).toBeInTheDocument();
      expect(document.documentElement.classList.contains("dark")).toBe(true);
    });

    await user.click(screen.getByRole("link", { name: /Profile & Privacy/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Appearance & Theme/i })).toBeInTheDocument();
    });

    const settingsGroup = screen.getByRole("radiogroup", { name: "Appearance theme" });
    const headerGroup = screen.getByRole("radiogroup", { name: "Theme mode" });
    expect(settingsGroup.querySelector('[aria-checked="true"]')).toHaveTextContent(/Dark/i);
    expect(headerGroup.querySelector('[aria-checked="true"]')).toHaveAttribute("aria-label", "Dark theme");

    const lightCardBtn = Array.from(settingsGroup.querySelectorAll('[role="radio"]')).find((el) =>
      el.textContent?.includes("Light")
    ) as HTMLElement;
    await user.click(lightCardBtn);

    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(headerGroup.querySelector('[aria-checked="true"]')).toHaveAttribute("aria-label", "Light theme");
  });

  it("reacts to OS prefers-color-scheme changes in System mode and stops reacting after manual override", async () => {
    let matchesDark = true;
    const listeners = new Set<(event: MediaQueryListEvent) => void>();
    const originalMatchMedia = window.matchMedia;

    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query === "(prefers-color-scheme: dark)" ? matchesDark : false,
      media: query,
      onchange: null,
      addEventListener: (_type: string, cb: (event: MediaQueryListEvent) => void) => {
        listeners.add(cb);
      },
      removeEventListener: (_type: string, cb: (event: MediaQueryListEvent) => void) => {
        listeners.delete(cb);
      },
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    try {
      vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
        return new Response(
          JSON.stringify({ error: { code: "UNAUTHORIZED", message: "No cookie" } }),
          { status: 401, headers: { "Content-Type": "application/json" } }
        );
      });

      const user = userEvent.setup();
      render(
        <ThemeProvider>
          <MemoryRouter initialEntries={["/auth"]}>
            <AuthProvider>
              <AppRoutes />
            </AuthProvider>
          </MemoryRouter>
        </ThemeProvider>
      );

      await waitFor(() => {
        expect(document.documentElement.classList.contains("dark")).toBe(true);
        expect(document.documentElement.dataset.themePreference).toBe("system");
      });

      matchesDark = false;
      act(() => {
        listeners.forEach((cb) => cb({ matches: false } as MediaQueryListEvent));
      });
      expect(document.documentElement.classList.contains("dark")).toBe(false);
      expect(document.documentElement.dataset.theme).toBe("light");

      await user.click(screen.getByRole("radio", { name: "Dark theme" }));
      expect(document.documentElement.classList.contains("dark")).toBe(true);

      matchesDark = false;
      act(() => {
        listeners.forEach((cb) => cb({ matches: false } as MediaQueryListEvent));
      });
      expect(document.documentElement.classList.contains("dark")).toBe(true);
      expect(document.documentElement.dataset.theme).toBe("dark");
    } finally {
      window.matchMedia = originalMatchMedia;
    }
  });
});

function buildSampleResult(overrides: Partial<AssessmentResult> = {}): AssessmentResult {
  return {
    model_family: "xgboost",
    config_id: "xgb_d5_lr0.05_unweighted",
    experiment_id: "C",
    protocol_version: "phase3_v1",
    artifact_sha256: "6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF",
    research_model_output: 0.081212345678,
    result_tier: "below_research_operating_points",
    result_tier_label: "Below Research Screening Operating Point",
    meets_screening_operating_point: false,
    meets_f1_operating_point: false,
    research_operating_points: {
      tau_screen: 0.16,
      tau_f1: 0.23,
      classification_note: "Research operating points only.",
    },
    combined_class_explanation: "Positive labels combine prediabetes and diabetes.",
    non_reassurance_notice:
      "Even a result below research operating points does not rule out prediabetes or diabetes.",
    calibration_and_uncertainty_note:
      "Cross-sectional BRFSS 2014 (~32.4% PPV at tau_screen=0.16 and ~38.0% PPV at tau_f1=0.23).",
    shap_explanation: {
      output_scale: "log_odds_raw",
      base_value: -2.6948,
      top_positive_factors: [
        { feature: "HighBP", domain_group: "H", shap_value: 0.4215 },
        { feature: "BMI", domain_group: "H", shap_value: 0.31 },
        { feature: "GenHlth", domain_group: "H", shap_value: 0.22 },
        { feature: "HighChol", domain_group: "H", shap_value: 0.11 },
        { feature: "Smoker", domain_group: "L", shap_value: 0.05 },
        { feature: "DiffWalk", domain_group: "H", shap_value: 0.01 },
      ],
      top_negative_factors: [
        { feature: "Age", domain_group: "D", shap_value: -0.355 },
        { feature: "PhysActivity", domain_group: "L", shap_value: -0.18 },
        { feature: "Income", domain_group: "D", shap_value: -0.09 },
        { feature: "Fruits", domain_group: "L", shap_value: -0.04 },
        { feature: "Education", domain_group: "D", shap_value: -0.02 },
        { feature: "Veggies", domain_group: "L", shap_value: -0.01 },
      ],
      caveat: "Statistical weights only, not causation.",
    },
    disclaimer: "Experimental research output only — not a personal diabetes-risk score.",
    ...overrides,
  };
}

const COMPLETE_21_INPUTS: Record<string, number> = {
  Smoker: 0,
  PhysActivity: 1,
  Fruits: 1,
  Veggies: 1,
  HvyAlcoholConsump: 0,
  HighBP: 1,
  HighChol: 0,
  CholCheck: 1,
  Stroke: 0,
  HeartDiseaseorAttack: 0,
  GenHlth: 3,
  MentHlth: 2,
  PhysHlth: 0,
  DiffWalk: 0,
  AnyHealthcare: 1,
  NoDocbcCost: 0,
  BMI: 28,
  Age: 7,
  Sex: 0,
  Education: 5,
  Income: 6,
};

describe("DiaPrevent Assessment Result Interpretation", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.theme;
    delete document.documentElement.dataset.themePreference;
    document.documentElement.style.colorScheme = "";
    vi.restoreAllMocks();
  });

  it("renders all three threshold categories accurately with exact numerical precision, boundary semantics, and U3 safety", () => {
    const { rerender, container } = render(<ResultCard result={buildSampleResult()} />);

    expect(
      screen.getByText("Your model output is below both research thresholds.")
    ).toBeInTheDocument();
    expect(
      screen.getByText(/output below both predefined research decision thresholds/i)
    ).toBeInTheDocument();
    expect(screen.getByTestId("research-model-output-primary")).toHaveTextContent("0.0812");
    expect(screen.getByTestId("research-model-output-exact")).toHaveTextContent("0.081212345678");
    expect(
      screen.getByText(
        "This is the model's estimated probability of the combined self-reported diabetes/prediabetes classification label in its research dataset. It is not a clinical diagnosis, a validated personal risk estimate, or a prediction of future diabetes."
      )
    ).toBeInTheDocument();
    expect(screen.getByText(/Not Crossed \(Below Screening Band\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Not Crossed \(Below F1 Band\)/i)).toBeInTheDocument();
    expect(container.textContent).not.toContain("predicted_probability");
    expect(container.textContent).not.toMatch(/percentage chance of developing diabetes/i);
    expect(container.textContent).not.toMatch(/You have diabetes|You are diabetic|diabetes-free/i);

    // Exact Screening Boundary: output === 0.16 -> crossed screening, below F1
    rerender(
      <ResultCard
        result={buildSampleResult({
          research_model_output: 0.16,
          result_tier: "research_screening_band",
          result_tier_label: "Meets Research Screening Operating Point",
          meets_screening_operating_point: true,
          meets_f1_operating_point: false,
        })}
      />
    );
    expect(screen.getByTestId("research-model-output-primary")).toHaveTextContent("0.1600");
    expect(screen.getByTestId("research-model-output-exact")).toHaveTextContent("0.16");
    expect(
      screen.getByText("Your model output crossed the screening research threshold.")
    ).toBeInTheDocument();
    expect(screen.getByText(/Crossed \(Meets \/ Exceeds Screening Band\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Not Crossed \(Below F1 Band\)/i)).toBeInTheDocument();

    // Exact F1 Boundary: output === 0.23 -> crossed both thresholds
    rerender(
      <ResultCard
        result={buildSampleResult({
          research_model_output: 0.23,
          result_tier: "research_balanced_band",
          result_tier_label: "Meets Research Screening & Balanced Operating Points",
          meets_screening_operating_point: true,
          meets_f1_operating_point: true,
        })}
      />
    );
    expect(screen.getByTestId("research-model-output-primary")).toHaveTextContent("0.2300");
    expect(screen.getByTestId("research-model-output-exact")).toHaveTextContent("0.23");
    expect(screen.getByText("Your model output is above both research thresholds.")).toBeInTheDocument();
    expect(screen.getByText(/Crossed \(Meets \/ Exceeds Screening Band\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Crossed \(Meets \/ Exceeds F1 Band\)/i)).toBeInTheDocument();

    // Direct helper boundary verification matching backend >= threshold booleans
    expect(
      getThresholdSummaryContent(
        buildSampleResult({
          result_tier: "research_screening_band",
          meets_screening_operating_point: true,
          meets_f1_operating_point: false,
        })
      ).tierKey
    ).toBe("screening_only");
    expect(
      getThresholdSummaryContent(
        buildSampleResult({
          result_tier: "research_balanced_band",
          meets_screening_operating_point: true,
          meets_f1_operating_point: true,
        })
      ).tierKey
    ).toBe("above_both");
  });

  it("displays top 5 positive and negative SHAP factors in exact order with human-readable labels", () => {
    render(<ResultCard result={buildSampleResult()} />);

    expect(screen.getByRole("heading", { name: /What Influenced Your Result\?/i })).toBeInTheDocument();
    expect(
      screen.getByText(/describe statistical associations, not medical causes/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Baseline expected log-odds: -2\.6948/i)).toBeInTheDocument();

    // Top 5 positive shown in order; 6th item (DiffWalk) truncated to top 5
    expect(screen.getByText("History of High Blood Pressure")).toBeInTheDocument();
    expect(screen.getByText("+0.4215")).toBeInTheDocument();
    expect(
      screen.getByText(/History of High Blood Pressure pushed the model output upward relative to its baseline/i)
    ).toBeInTheDocument();
    expect(screen.queryByText(/Difficulty Walking or Climbing Stairs/)).not.toBeInTheDocument();

    // Top 5 negative shown in order; 6th item (Veggies) truncated to top 5
    expect(screen.getByText("Adult Age Bracket (18+)")).toBeInTheDocument();
    expect(screen.getByText("-0.3550")).toBeInTheDocument();
    expect(
      screen.getByText(/Adult Age Bracket \(18\+\) pushed the model output downward relative to its baseline/i)
    ).toBeInTheDocument();
    expect(screen.queryByText(/Daily Vegetable Consumption/)).not.toBeInTheDocument();
  });

  it("renders all 21 decoded BRFSS features grouped cleanly and flags missing inputs explicitly", () => {
    const { rerender } = render(<SubmittedHealthSummary inputs={COMPLETE_21_INPUTS} />);

    expect(screen.getByText("21 / 21 answers recorded")).toBeInTheDocument();
    expect(screen.getByText(/Health & Healthcare Access Indicators \(12\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Lifestyle Indicators \(5\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Demographic Indicators \(4\)/i)).toBeInTheDocument();

    for (const feature of BRFSS_21_FEATURES) {
      expect(screen.getByRole("heading", { level: 5, name: feature.label })).toBeInTheDocument();
      expect(screen.getByText(feature.description)).toBeInTheDocument();
    }

    expect(screen.getByText("28 kg/m² (whole unit)")).toBeInTheDocument();
    expect(screen.getByText("Good")).toBeInTheDocument();
    expect(screen.getByText("50-54")).toBeInTheDocument();
    expect(screen.getByText("Female")).toBeInTheDocument();
    expect(screen.getByText("$35,000 to <$50,000")).toBeInTheDocument();

    // Missing input handling: omit BMI, GenHlth, and Smoker
    const partialInputs = { ...COMPLETE_21_INPUTS };
    delete partialInputs.BMI;
    delete partialInputs.GenHlth;
    delete partialInputs.Smoker;

    rerender(<SubmittedHealthSummary inputs={partialInputs} />);
    expect(screen.getByText("18 / 21 answers recorded")).toBeInTheDocument();
    expect(
      screen.getByText(/3 of the 21 expected survey fields are missing or unrecorded/i)
    ).toBeInTheDocument();
    expect(screen.getAllByText("Missing / not recorded")).toHaveLength(3);
  });

  it("preserves AssessmentDetailPage history loading, practical next steps, and dark theme styling", async () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "dark");

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({
            user: {
              id: "user-detail",
              email: "detail@example.edu",
              is_adult: true,
              diabetes_care_status: "none",
              pathway: "adult_assessment",
            },
            access_token: "tok-detail",
            token_type: "bearer",
            expires_in_sec: 900,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/profile")) {
        return new Response(
          JSON.stringify({
            user_id: "user-detail",
            email: "detail@example.edu",
            display_name: "Detail Tester",
            is_adult: true,
            diabetes_care_status: "none",
            pathway: "adult_assessment",
            preferred_units: "metric",
            age_bracket_default: 7,
            sex_default: 0,
            onboarding_complete: true,
            consents: {
              privacy_policy: {
                consent_type: "privacy_policy",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
              research_ml_disclaimer: {
                consent_type: "research_ml_disclaimer",
                policy_version: "2026.1",
                accepted: true,
                recorded_at: "2026-12-17T00:00:00Z",
              },
              ai_coach_disclaimer: null,
            },
            eligibility: {
              pathway: "adult_assessment",
              eligible_for_research_ml: true,
              eligible_for_ai_coach: false,
              block_reason_code: null,
              block_message: null,
              missing_consents: [],
              pathway_guidance: "Eligible",
            },
            created_at: "2026-12-17T00:00:00Z",
            updated_at: "2026-12-17T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/assessments/assess-123")) {
        return new Response(
          JSON.stringify({
            assessment_id: "assess-123",
            created_at: "2026-12-20T12:00:00Z",
            experiment_id: "C",
            height_cm: 170,
            weight_kg: 81,
            bmi_used: 28,
            age_bracket: 7,
            gen_hlth: 3,
            inputs: COMPLETE_21_INPUTS,
            result: buildSampleResult({
              result_tier: "research_screening_band",
              result_tier_label: "Meets Research Screening Operating Point",
              meets_screening_operating_point: true,
              meets_f1_operating_point: false,
            }),
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response("{}", { status: 200 });
    });

    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={["/assessments/assess-123"]}>
          <AuthProvider>
            <Routes>
              <Route path="/assessments/:assessmentId" element={<AssessmentDetailPage />} />
            </Routes>
          </AuthProvider>
        </MemoryRouter>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(
        screen.getByText("Your model output crossed the screening research threshold.")
      ).toBeInTheDocument();
    });

    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(screen.getByRole("heading", { name: /Actual Model Output and Research Threshold Comparison/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /What Influenced Your Result\?/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Your Submitted Health Information/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /What Should You Do Next\?/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Scientific Limitations and Research Details/i })).toBeInTheDocument();
    expect(screen.getByText(/Maintain regular physical activity/i)).toBeInTheDocument();
    expect(screen.getByText(/Non-Reassurance Notice/i)).toBeInTheDocument();
    expect(screen.getByText(/Saved Survey Input Snapshot/i)).toBeInTheDocument();
  });
});
