import { ApiRequestError } from "../api/client";
import type { CareStatus, Pathway, ResultTier } from "../types/api";

export const CARE_STATUS_LABELS: Record<CareStatus, string> = {
  none: "No known diabetes or prediabetes",
  unsure: "Unsure of current diabetes status",
  prediabetes: "Known prediabetes",
  diagnosed_type2: "Diagnosed Type 2 diabetes",
  diagnosed_type1: "Diagnosed Type 1 diabetes",
  diagnosed_gestational: "Diagnosed gestational diabetes",
  diagnosed_other: "Other diagnosed diabetes subtype",
};

export const PATHWAY_LABELS: Record<Pathway, string> = {
  adult_assessment: "Adult Experimental Assessment",
  status_clarification_educational: "Status Clarification Pathway",
  prediabetes_support: "Prediabetes Support Pathway",
  diagnosed_support: "Diagnosed Care Support Pathway",
  pediatric_blocked: "Youth (<18) Educational Pathway",
};

export const RESULT_TIER_BADGES: Record<ResultTier, string> = {
  below_research_operating_points: "Below Research Thresholds",
  research_screening_band: "Screening Band (τ ≥ 0.16)",
  research_balanced_band: "Balanced Band (τ ≥ 0.23)",
};

export const BRFSS_AGE_LABELS: Record<string, string> = {
  "1": "18–24 years",
  "2": "25–29 years",
  "3": "30–34 years",
  "4": "35–39 years",
  "5": "40–44 years",
  "6": "45–49 years",
  "7": "50–54 years",
  "8": "55–59 years",
  "9": "60–64 years",
  "10": "65–69 years",
  "11": "70–74 years",
  "12": "75–79 years",
  "13": "80+ years",
};

export const BRFSS_GENHLTH_LABELS: Record<string, string> = {
  "1": "Excellent",
  "2": "Very good",
  "3": "Good",
  "4": "Fair",
  "5": "Poor",
};

export function formatCareStatus(status: CareStatus): string {
  return CARE_STATUS_LABELS[status] ?? status;
}

export function formatPathway(pathway: Pathway): string {
  return PATHWAY_LABELS[pathway] ?? pathway;
}

export function formatResultTierBadge(tier: ResultTier): string {
  return RESULT_TIER_BADGES[tier] ?? tier;
}

export function formatApiErrorMessage(err: unknown, fallback: string): string {
  if (err instanceof ApiRequestError) {
    if (err.status === 429 && err.details && typeof err.details === "object") {
      const retry = (err.details as Record<string, unknown>).retry_after_sec;
      if (typeof retry === "number" && retry > 0) {
        return `${err.message} Try again in about ${retry} seconds.`;
      }
    }
    return err.message || fallback;
  }
  if (err instanceof Error && err.message.trim()) {
    return fallback;
  }
  return fallback;
}
