import type { AssessmentResult, FeatureSchemaItem } from "../types/api";

export type DomainGroup = "L" | "H" | "D";

export interface BrfssFeatureMetadata {
  order: number;
  name: string;
  domainGroup: DomainGroup;
  valueType: "binary" | "ordinal" | "integer";
  minValue: number;
  maxValue: number;
  label: string;
  description: string;
  choices: Record<string, string> | null;
  measurementUnit?: string;
  codingNote?: string;
}

export const DOMAIN_SECTION_META: Record<
  DomainGroup,
  { title: string; badge: string; description: string }
> = {
  H: {
    title: "Health & Healthcare Access Indicators",
    badge: "Health Indicators",
    description:
      "Self-reported medical history, physical/mental health days, BMI, and healthcare access from the CDC BRFSS survey.",
  },
  L: {
    title: "Lifestyle Indicators",
    badge: "Lifestyle Indicators",
    description:
      "Self-reported habits covering leisure exercise, fruit and vegetable intake, lifetime smoking, and heavy alcohol use.",
  },
  D: {
    title: "Demographic Indicators",
    badge: "Demographic Indicators",
    description:
      "Adult age bracket, sex, education level, and household income bracket used by the survey model.",
  },
};

export const BRFSS_21_FEATURES: readonly BrfssFeatureMetadata[] = [
  {
    order: 1,
    name: "Smoker",
    domainGroup: "L",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Lifetime Smoking (>= 100 Cigarettes)",
    description: "Have you smoked at least 100 cigarettes in your entire life?",
    choices: { "0": "No", "1": "Yes" },
    codingNote: "Measures lifetime threshold (>=100 cigarettes, ~5 packs), not current daily cigarette count.",
  },
  {
    order: 2,
    name: "PhysActivity",
    domainGroup: "L",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Recent Leisure Physical Activity",
    description: "Physical activity or exercise during the past 30 days outside of regular job?",
    choices: { "0": "No", "1": "Yes" },
    codingNote: "Captures non-work leisure physical activity over the past 30 days.",
  },
  {
    order: 3,
    name: "Fruits",
    domainGroup: "L",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Daily Fruit Consumption",
    description: "Consume fruit 1 or more times per day?",
    choices: { "0": "No", "1": "Yes" },
  },
  {
    order: 4,
    name: "Veggies",
    domainGroup: "L",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Daily Vegetable Consumption",
    description: "Consume vegetables 1 or more times per day?",
    choices: { "0": "No", "1": "Yes" },
  },
  {
    order: 5,
    name: "HvyAlcoholConsump",
    domainGroup: "L",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Heavy Alcohol Consumption",
    description: "Adult men having >14 drinks/week or adult women having >7 drinks/week.",
    choices: { "0": "No", "1": "Yes" },
    codingNote: "Uses CDC BRFSS sex-specific weekly thresholds (>14 drinks/wk men; >7 drinks/wk women).",
  },
  {
    order: 6,
    name: "HighBP",
    domainGroup: "H",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "History of High Blood Pressure",
    description: "Ever told by a healthcare professional that you have high blood pressure?",
    choices: { "0": "No", "1": "Yes" },
  },
  {
    order: 7,
    name: "HighChol",
    domainGroup: "H",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "History of High Cholesterol",
    description: "Ever told by a healthcare professional that your blood cholesterol is high?",
    choices: { "0": "No", "1": "Yes" },
  },
  {
    order: 8,
    name: "CholCheck",
    domainGroup: "H",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Cholesterol Check in Past 5 Years",
    description: "Had your blood cholesterol checked within the past 5 years?",
    choices: { "0": "No", "1": "Yes" },
    codingNote: "Indicates whether cholesterol was tested within 5 years, not whether the reading was high.",
  },
  {
    order: 9,
    name: "Stroke",
    domainGroup: "H",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "History of Stroke",
    description: "Ever told you had a stroke?",
    choices: { "0": "No", "1": "Yes" },
  },
  {
    order: 10,
    name: "HeartDiseaseorAttack",
    domainGroup: "H",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Coronary Heart Disease or Myocardial Infarction",
    description: "Ever reported coronary heart disease (CHD) or myocardial infarction (MI)?",
    choices: { "0": "No", "1": "Yes" },
  },
  {
    order: 11,
    name: "GenHlth",
    domainGroup: "H",
    valueType: "ordinal",
    minValue: 1,
    maxValue: 5,
    label: "Self-Rated General Health",
    description: "In general, would you say your health is (1 Excellent to 5 Poor)?",
    choices: {
      "1": "Excellent",
      "2": "Very good",
      "3": "Good",
      "4": "Fair",
      "5": "Poor",
    },
    codingNote: "Reverse-scored ordinal scale: 1 = Excellent and 5 = Poor (higher codes mean poorer health).",
  },
  {
    order: 12,
    name: "MentHlth",
    domainGroup: "H",
    valueType: "integer",
    minValue: 0,
    maxValue: 30,
    label: "Poor Mental Health Days (Past 30 Days)",
    description: "Number of days during the past 30 days when mental health was not good (0-30).",
    choices: null,
    measurementUnit: "days (0–30)",
    codingNote: "Actual day count in the past 30 days; 0 means no days of poor mental health.",
  },
  {
    order: 13,
    name: "PhysHlth",
    domainGroup: "H",
    valueType: "integer",
    minValue: 0,
    maxValue: 30,
    label: "Poor Physical Health Days (Past 30 Days)",
    description: "Number of days during the past 30 days when physical health was not good (0-30).",
    choices: null,
    measurementUnit: "days (0–30)",
    codingNote: "Actual day count in the past 30 days; 0 means no days of physical illness or injury.",
  },
  {
    order: 14,
    name: "DiffWalk",
    domainGroup: "H",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Difficulty Walking or Climbing Stairs",
    description: "Do you have serious difficulty walking or climbing stairs?",
    choices: { "0": "No", "1": "Yes" },
  },
  {
    order: 15,
    name: "AnyHealthcare",
    domainGroup: "H",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Health Care Coverage",
    description: "Do you have any kind of health care coverage (insurance, prepaid plan, etc.)?",
    choices: { "0": "No", "1": "Yes" },
  },
  {
    order: 16,
    name: "NoDocbcCost",
    domainGroup: "H",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Deferred Doctor Visit Due to Cost",
    description:
      "Was there a time in the past 12 months when you needed a doctor but could not see one due to cost?",
    choices: { "0": "No", "1": "Yes" },
    codingNote: "Code 1 means care was skipped or delayed because of cost in the past 12 months.",
  },
  {
    order: 17,
    name: "BMI",
    domainGroup: "H",
    valueType: "integer",
    minValue: 10,
    maxValue: 100,
    label: "Body Mass Index (Whole Integer)",
    description: "Integer BMI computed from height and weight rounded to nearest whole unit (10-100).",
    choices: null,
    measurementUnit: "kg/m² (rounded whole unit)",
    codingNote: "Stored and evaluated as a rounded whole integer, matching the BRFSS dataset.",
  },
  {
    order: 18,
    name: "Age",
    domainGroup: "D",
    valueType: "ordinal",
    minValue: 1,
    maxValue: 13,
    label: "Adult Age Bracket (18+)",
    description: "BRFSS 13-level adult age bracket (1 = 18-24 through 13 = 80+).",
    choices: {
      "1": "18-24",
      "2": "25-29",
      "3": "30-34",
      "4": "35-39",
      "5": "40-44",
      "6": "45-49",
      "7": "50-54",
      "8": "55-59",
      "9": "60-64",
      "10": "65-69",
      "11": "70-74",
      "12": "75-79",
      "13": "80+",
    },
    codingNote: "Encoded category 1–13 representing 5-year adult age groups, not age in years.",
  },
  {
    order: 19,
    name: "Sex",
    domainGroup: "D",
    valueType: "binary",
    minValue: 0,
    maxValue: 1,
    label: "Sex",
    description: "Respondent sex coded as 0 = Female, 1 = Male.",
    choices: { "0": "Female", "1": "Male" },
    codingNote: "Encoded as 0 = Female, 1 = Male in the BRFSS dataset.",
  },
  {
    order: 20,
    name: "Education",
    domainGroup: "D",
    valueType: "ordinal",
    minValue: 1,
    maxValue: 6,
    label: "Education Level",
    description: "BRFSS 6-level highest grade or year of school completed (1-6).",
    choices: {
      "1": "Never attended school or only kindergarten",
      "2": "Grades 1 through 8 (Elementary)",
      "3": "Grades 9 through 11 (Some high school)",
      "4": "Grade 12 or GED (High school graduate)",
      "5": "College 1-3 years (Some college or technical school)",
      "6": "College 4 years or more (College graduate)",
    },
    codingNote: "Encoded category 1–6 representing highest education level completed.",
  },
  {
    order: 21,
    name: "Income",
    domainGroup: "D",
    valueType: "ordinal",
    minValue: 1,
    maxValue: 8,
    label: "Household Income Bracket",
    description: "BRFSS 8-level annual household income category (1 = <$10,000 to 8 = >=$75,000).",
    choices: {
      "1": "Less than $10,000",
      "2": "$10,000 to <$15,000",
      "3": "$15,000 to <$20,000",
      "4": "$20,000 to <$25,000",
      "5": "$25,000 to <$35,000",
      "6": "$35,000 to <$50,000",
      "7": "$50,000 to <$75,000",
      "8": "$75,000 or more",
    },
    codingNote: "Encoded category 1–8 representing household income bands in USD.",
  },
];

export const BRFSS_FEATURE_BY_NAME: Record<string, BrfssFeatureMetadata> = Object.fromEntries(
  BRFSS_21_FEATURES.map((item) => [item.name, item])
);

export function getFeatureLabel(name: string): string {
  return BRFSS_FEATURE_BY_NAME[name]?.label ?? name;
}

export function getDomainLabel(group: DomainGroup): string {
  return DOMAIN_SECTION_META[group].badge;
}

export interface TranslatedBrfssValue {
  feature: BrfssFeatureMetadata;
  isMissing: boolean;
  rawValue: number | null;
  displayValue: string;
  kindBadge: string;
  codeCaption: string | null;
}

export function buildFeatureCatalog(
  schemaFeatures?: FeatureSchemaItem[]
): readonly BrfssFeatureMetadata[] {
  if (!schemaFeatures || schemaFeatures.length === 0) {
    return BRFSS_21_FEATURES;
  }
  const byName = new Map<string, FeatureSchemaItem>(
    schemaFeatures.map((item) => [item.name, item])
  );
  return BRFSS_21_FEATURES.map((base) => {
    const remote = byName.get(base.name);
    if (!remote) return base;
    return {
      ...base,
      label: remote.label || base.label,
      description: remote.description || base.description,
      choices: remote.choices ?? base.choices,
      minValue: remote.min_value,
      maxValue: remote.max_value,
    };
  });
}

export function translateBrfssInput(
  feature: BrfssFeatureMetadata,
  inputs: Record<string, number> | null | undefined
): TranslatedBrfssValue {
  const raw = inputs && Object.prototype.hasOwnProperty.call(inputs, feature.name)
    ? inputs[feature.name]
    : undefined;

  if (raw === undefined || raw === null || typeof raw !== "number" || !Number.isFinite(raw)) {
    return {
      feature,
      isMissing: true,
      rawValue: null,
      displayValue: "Missing / not recorded",
      kindBadge:
        feature.valueType === "integer"
          ? "Numerical Measurement"
          : feature.valueType === "ordinal"
            ? "Encoded Category"
            : "Yes / No Indicator",
      codeCaption: "No value stored in snapshot",
    };
  }

  if (feature.valueType === "integer") {
    const unit =
      feature.name === "BMI"
        ? `${raw} kg/m² (whole unit)`
        : `${raw} ${raw === 1 ? "day" : "days"} of past 30`;
    return {
      feature,
      isMissing: false,
      rawValue: raw,
      displayValue: unit,
      kindBadge: "Numerical Measurement",
      codeCaption: `Range ${feature.minValue}–${feature.maxValue}`,
    };
  }

  const mappedChoice = feature.choices?.[String(raw)];
  if (feature.valueType === "binary") {
    return {
      feature,
      isMissing: false,
      rawValue: raw,
      displayValue: mappedChoice ?? `Unrecognized code (${raw})`,
      kindBadge: "Yes / No Indicator",
      codeCaption: `Encoded code: ${raw}`,
    };
  }

  return {
    feature,
    isMissing: false,
    rawValue: raw,
    displayValue: mappedChoice ?? `Unrecognized code (${raw})`,
    kindBadge: "Encoded Category",
    codeCaption: `Encoded category ${raw} of ${feature.maxValue}`,
  };
}

export interface ThresholdSummaryContent {
  tierKey: "below_both" | "screening_only" | "above_both";
  heading: string;
  explanation: string;
  shortStatus: string;
}

export function getThresholdSummaryContent(result: AssessmentResult): ThresholdSummaryContent {
  if (result.meets_f1_operating_point || result.result_tier === "research_balanced_band") {
    return {
      tierKey: "above_both",
      heading: "Your model output is above both research thresholds.",
      explanation:
        "Your submitted information produced a model output above both predefined research decision thresholds.",
      shortStatus: "Above both thresholds",
    };
  }
  if (result.meets_screening_operating_point || result.result_tier === "research_screening_band") {
    return {
      tierKey: "screening_only",
      heading: "Your model output crossed the screening research threshold.",
      explanation:
        "The model output crossed the screening threshold but remained below the second research threshold.",
      shortStatus: "Crossed screening threshold only",
    };
  }
  return {
    tierKey: "below_both",
    heading: "Your model output is below both research thresholds.",
    explanation:
      "Based on the information you submitted, the model produced an output below both predefined research decision thresholds.",
    shortStatus: "Below both thresholds",
  };
}
