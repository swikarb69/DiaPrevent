export type CareStatus =
  | "none"
  | "unsure"
  | "prediabetes"
  | "diagnosed_type2"
  | "diagnosed_type1"
  | "diagnosed_gestational"
  | "diagnosed_other";

export type ConsentType =
  | "privacy_policy"
  | "research_ml_disclaimer"
  | "ai_coach_disclaimer";

export type Pathway =
  | "adult_assessment"
  | "status_clarification_educational"
  | "prediabetes_support"
  | "diagnosed_support"
  | "pediatric_blocked";

export type ResultTier =
  | "below_research_operating_points"
  | "research_screening_band"
  | "research_balanced_band";

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown> | Array<Record<string, unknown>> | null;
    request_id?: string | null;
  };
}

export interface UserSummary {
  id: string;
  email: string;
  is_adult: boolean;
  diabetes_care_status: CareStatus;
  pathway: Pathway;
}

export interface AuthResponse {
  user: UserSummary;
  access_token: string;
  token_type: "bearer";
  expires_in_sec: number;
}

export interface ConsentSummary {
  consent_type: ConsentType;
  policy_version: string;
  accepted: boolean;
  recorded_at: string;
}

export interface ConsentRecord extends ConsentSummary {
  id: string;
}

export interface ConsentListResponse {
  latest: Record<ConsentType, ConsentRecord | null>;
  history: ConsentRecord[];
}

export interface EligibilityStatus {
  pathway: Pathway;
  eligible_for_research_ml: boolean;
  eligible_for_ai_coach: boolean;
  block_reason_code: string | null;
  block_message: string | null;
  missing_consents: ConsentType[];
  pathway_guidance: string;
}

export interface ProfileResponse {
  user_id: string;
  email: string;
  display_name: string | null;
  is_adult: boolean;
  diabetes_care_status: CareStatus;
  pathway: Pathway;
  preferred_units: "metric" | "imperial";
  age_bracket_default: number | null;
  sex_default: number | null;
  onboarding_complete: boolean;
  consents: Record<ConsentType, ConsentSummary | null>;
  eligibility: EligibilityStatus;
  created_at: string;
  updated_at: string;
}

export interface FeatureSchemaItem {
  order: number;
  name: string;
  domain_group: "L" | "H" | "D";
  value_type: "binary" | "ordinal" | "integer";
  min_value: number;
  max_value: number;
  label: string;
  description: string;
  choices: Record<string, string> | null;
}

export interface AssessmentSchemaResponse {
  experiment_id: string;
  model_family: string;
  config_id: string;
  protocol_version: string;
  num_features: number;
  features: FeatureSchemaItem[];
  limitations_summary: string;
}

export interface ShapFactor {
  feature: string;
  domain_group: "L" | "H" | "D";
  shap_value: number;
}

export interface ShapExplanation {
  output_scale: "log_odds_raw";
  base_value: number;
  top_positive_factors: ShapFactor[];
  top_negative_factors: ShapFactor[];
  caveat: string;
}

export interface AssessmentResult {
  model_family: string;
  config_id: string;
  experiment_id: string;
  protocol_version: string;
  artifact_sha256: string;
  research_model_output: number;
  result_tier: ResultTier;
  result_tier_label: string;
  meets_screening_operating_point: boolean;
  meets_f1_operating_point: boolean;
  research_operating_points: {
    tau_screen: number;
    tau_f1: number;
    classification_note: string;
  };
  combined_class_explanation: string;
  non_reassurance_notice: string;
  calibration_and_uncertainty_note: string;
  shap_explanation: ShapExplanation | null;
  disclaimer: string;
}

export interface AssessmentCreateResponse {
  assessment_id: string;
  created_at: string;
  result: AssessmentResult;
}

export interface AssessmentHistoryItem {
  assessment_id: string;
  created_at: string;
  experiment_id: string;
  bmi_used: number;
  age_bracket: number;
  gen_hlth: number;
  result_tier: ResultTier;
  result_tier_label: string;
  meets_screening_operating_point: boolean;
  meets_f1_operating_point: boolean;
}

export interface AssessmentListResponse {
  items: AssessmentHistoryItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface AssessmentDetailResponse {
  assessment_id: string;
  created_at: string;
  experiment_id: string;
  height_cm: number | null;
  weight_kg: number | null;
  bmi_used: number;
  age_bracket: number;
  gen_hlth: number;
  inputs: Record<string, number>;
  result: AssessmentResult;
}

export interface DashboardSummaryResponse {
  pathway: Pathway;
  diabetes_care_status: CareStatus;
  is_adult: boolean;
  onboarding_complete: boolean;
  eligible_for_research_ml: boolean;
  eligible_for_ai_coach: boolean;
  total_assessments: number;
  latest_assessment: AssessmentHistoryItem | null;
  recent_assessments: AssessmentHistoryItem[];
  educational_notices: string[];
  secondary_extensions_enabled: boolean;
}

export interface Citation {
  source_id: string;
  title: string;
  url: string;
}

export interface CoachConversation {
  id: string;
  assessment_id: string | null;
  pathway_mode: Pathway;
  title: string | null;
  created_at: string;
  updated_at: string;
}

export interface CoachConversationListResponse {
  items: CoachConversation[];
  total: number;
}

export interface CoachMessage {
  id: string;
  role: "user" | "assistant" | "system_notice";
  content: string;
  citations: Citation[];
  emergency_triggered: boolean;
  guardrail_flags: Record<string, unknown> | null;
  disclaimer: string;
  created_at: string;
}

export interface CoachMessageListResponse {
  conversation: CoachConversation;
  messages: CoachMessage[];
}

export interface CoachMessageSendResponse {
  user_message: CoachMessage;
  message: CoachMessage;
}
