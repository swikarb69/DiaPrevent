import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { PathwayBanner } from "../components/PathwayBanner";
import { ResultCard } from "../components/ResultCard";
import { AuthProvider } from "../context/AuthContext";
import type { AssessmentResult } from "../types/api";

describe("DiaPrevent Frontend MVP", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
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
});
