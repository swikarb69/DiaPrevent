"""Pydantic v2 schemas and canonical BRFSS metadata for research ML assessments and dashboard."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.schemas.auth import CareStatusLiteral, PathwayLiteral

FEATURE_ORDER: tuple[str, ...] = (
    "Smoker",
    "PhysActivity",
    "Fruits",
    "Veggies",
    "HvyAlcoholConsump",
    "HighBP",
    "HighChol",
    "CholCheck",
    "Stroke",
    "HeartDiseaseorAttack",
    "GenHlth",
    "MentHlth",
    "PhysHlth",
    "DiffWalk",
    "AnyHealthcare",
    "NoDocbcCost",
    "BMI",
    "Age",
    "Sex",
    "Education",
    "Income",
)

FEATURE_DOMAIN_GROUP: dict[str, Literal["L", "H", "D"]] = {
    "Smoker": "L",
    "PhysActivity": "L",
    "Fruits": "L",
    "Veggies": "L",
    "HvyAlcoholConsump": "L",
    "HighBP": "H",
    "HighChol": "H",
    "CholCheck": "H",
    "Stroke": "H",
    "HeartDiseaseorAttack": "H",
    "GenHlth": "H",
    "MentHlth": "H",
    "PhysHlth": "H",
    "DiffWalk": "H",
    "AnyHealthcare": "H",
    "NoDocbcCost": "H",
    "BMI": "H",
    "Age": "D",
    "Sex": "D",
    "Education": "D",
    "Income": "D",
}

ResultTierLiteral = Literal[
    "below_research_operating_points",
    "research_screening_band",
    "research_balanced_band",
]


def _require_strict_int(value: Any) -> int:
    """Reject booleans, strings, None, and non-integer floats for exact BRFSS code integrity."""
    if isinstance(value, bool):
        raise ValueError("Boolean values are not permitted; provide an explicit integer code.")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value.is_integer():
            return int(value)
        raise ValueError("Fractional floats are not permitted; provide an exact integer value.")
    raise ValueError("Expected an exact integer value.")


StrictInt = Annotated[int, BeforeValidator(_require_strict_int)]
BinaryInt = Annotated[int, BeforeValidator(_require_strict_int), Field(ge=0, le=1)]


class AssessmentInputsIn(BaseModel):
    """Exact 21-feature CDC BRFSS adult survey input vector matching XGBoost Primary C."""

    model_config = ConfigDict(extra="forbid")

    Smoker: BinaryInt
    PhysActivity: BinaryInt
    Fruits: BinaryInt
    Veggies: BinaryInt
    HvyAlcoholConsump: BinaryInt
    HighBP: BinaryInt
    HighChol: BinaryInt
    CholCheck: BinaryInt
    Stroke: BinaryInt
    HeartDiseaseorAttack: BinaryInt
    GenHlth: Annotated[int, BeforeValidator(_require_strict_int), Field(ge=1, le=5)]
    MentHlth: Annotated[int, BeforeValidator(_require_strict_int), Field(ge=0, le=30)]
    PhysHlth: Annotated[int, BeforeValidator(_require_strict_int), Field(ge=0, le=30)]
    DiffWalk: BinaryInt
    AnyHealthcare: BinaryInt
    NoDocbcCost: BinaryInt
    BMI: Annotated[int, BeforeValidator(_require_strict_int), Field(ge=10, le=100)]
    Age: Annotated[int, BeforeValidator(_require_strict_int), Field(ge=1, le=13)]
    Sex: BinaryInt
    Education: Annotated[int, BeforeValidator(_require_strict_int), Field(ge=1, le=6)]
    Income: Annotated[int, BeforeValidator(_require_strict_int), Field(ge=1, le=8)]

    def to_ordered_dict(self) -> dict[str, int]:
        """Return feature dict strictly ordered by `FEATURE_ORDER`."""
        return {name: int(getattr(self, name)) for name in FEATURE_ORDER}


class AssessmentCreateRequest(BaseModel):
    """Assessment submission payload supporting optional height/weight metadata."""

    model_config = ConfigDict(extra="forbid")

    include_local_shap: bool = True
    height_cm: float | None = Field(default=None, ge=50.0, le=260.0)
    weight_kg: float | None = Field(default=None, ge=20.0, le=400.0)
    inputs: AssessmentInputsIn


class ResearchOperatingPointsOut(BaseModel):
    """Frozen Phase 3 validation operating-point thresholds (`tau_screen` and `tau_f1`)."""

    tau_screen: float
    tau_f1: float
    classification_note: str


class ShapFactorOut(BaseModel):
    """Single directional parent-feature contribution on log-odds scale."""

    feature: str
    domain_group: Literal["L", "H", "D"]
    shap_value: float


class ShapExplanationOut(BaseModel):
    """Local single-row interventional SHAP summary anchored to Phase 3 background."""

    output_scale: Literal["log_odds_raw"]
    base_value: float
    top_positive_factors: list[ShapFactorOut]
    top_negative_factors: list[ShapFactorOut]
    caveat: str


class AssessmentResultOut(BaseModel):
    """Qualified experimental output including exact persisted `research_model_output` (`0–1` scale)."""

    model_family: str
    config_id: str
    experiment_id: str
    protocol_version: str
    artifact_sha256: str
    research_model_output: float = Field(ge=0.0, le=1.0)
    result_tier: ResultTierLiteral
    result_tier_label: str
    meets_screening_operating_point: bool
    meets_f1_operating_point: bool
    research_operating_points: ResearchOperatingPointsOut
    combined_class_explanation: str
    non_reassurance_notice: str
    calibration_and_uncertainty_note: str
    shap_explanation: ShapExplanationOut | None = None
    disclaimer: str


class AssessmentCreateResponse(BaseModel):
    """Response returned upon completing an authorized research assessment (`201 Created`)."""

    assessment_id: uuid.UUID
    created_at: datetime
    result: AssessmentResultOut


class AssessmentHistoryItemOut(BaseModel):
    """Summary row for paginated user assessment history (`GET /assessments`)."""

    assessment_id: uuid.UUID
    created_at: datetime
    experiment_id: str
    bmi_used: int
    age_bracket: int
    gen_hlth: int
    result_tier: ResultTierLiteral
    result_tier_label: str
    meets_screening_operating_point: bool
    meets_f1_operating_point: bool


class AssessmentListResponse(BaseModel):
    """Paginated owner-scoped list of past assessments."""

    items: list[AssessmentHistoryItemOut]
    total: int
    limit: int
    offset: int


class AssessmentDetailOut(BaseModel):
    """Detailed saved inputs, qualified categorical outcome, and SHAP record."""

    assessment_id: uuid.UUID
    created_at: datetime
    experiment_id: str
    height_cm: float | None = None
    weight_kg: float | None = None
    bmi_used: int
    age_bracket: int
    gen_hlth: int
    inputs: dict[str, int]
    result: AssessmentResultOut


class FeatureSchemaItemOut(BaseModel):
    """Metadata describing a single BRFSS predictor expected by `/assessments`."""

    order: int
    name: str
    domain_group: Literal["L", "H", "D"]
    value_type: Literal["binary", "ordinal", "integer"]
    min_value: int
    max_value: int
    label: str
    description: str
    choices: dict[str, str] | None = None


class AssessmentSchemaResponse(BaseModel):
    """Schema & scientific boundary specification for `GET /assessments/schema`."""

    experiment_id: str
    model_family: str
    config_id: str
    protocol_version: str
    num_features: int
    features: list[FeatureSchemaItemOut]
    limitations_summary: str


class DashboardSummaryOut(BaseModel):
    """Aggregate summary for authenticated user dashboard (honest empty state when 0 runs)."""

    pathway: PathwayLiteral
    diabetes_care_status: CareStatusLiteral
    is_adult: bool
    onboarding_complete: bool
    eligible_for_research_ml: bool
    eligible_for_ai_coach: bool
    total_assessments: int
    latest_assessment: AssessmentHistoryItemOut | None = None
    recent_assessments: list[AssessmentHistoryItemOut] = Field(default_factory=list)
    educational_notices: list[str]
    secondary_extensions_enabled: bool = False


FEATURE_SCHEMA_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "order": 1,
        "name": "Smoker",
        "domain_group": "L",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Lifetime Smoking (>= 100 Cigarettes)",
        "description": "Have you smoked at least 100 cigarettes in your entire life?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 2,
        "name": "PhysActivity",
        "domain_group": "L",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Recent Leisure Physical Activity",
        "description": "Physical activity or exercise during the past 30 days outside of regular job?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 3,
        "name": "Fruits",
        "domain_group": "L",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Daily Fruit Consumption",
        "description": "Consume fruit 1 or more times per day?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 4,
        "name": "Veggies",
        "domain_group": "L",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Daily Vegetable Consumption",
        "description": "Consume vegetables 1 or more times per day?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 5,
        "name": "HvyAlcoholConsump",
        "domain_group": "L",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Heavy Alcohol Consumption",
        "description": "Adult men having >14 drinks/week or adult women having >7 drinks/week.",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 6,
        "name": "HighBP",
        "domain_group": "H",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "History of High Blood Pressure",
        "description": "Ever told by a healthcare professional that you have high blood pressure?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 7,
        "name": "HighChol",
        "domain_group": "H",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "History of High Cholesterol",
        "description": "Ever told by a healthcare professional that your blood cholesterol is high?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 8,
        "name": "CholCheck",
        "domain_group": "H",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Cholesterol Check in Past 5 Years",
        "description": "Had your blood cholesterol checked within the past 5 years?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 9,
        "name": "Stroke",
        "domain_group": "H",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "History of Stroke",
        "description": "Ever told you had a stroke?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 10,
        "name": "HeartDiseaseorAttack",
        "domain_group": "H",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Coronary Heart Disease or Myocardial Infarction",
        "description": "Ever reported coronary heart disease (CHD) or myocardial infarction (MI)?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 11,
        "name": "GenHlth",
        "domain_group": "H",
        "value_type": "ordinal",
        "min_value": 1,
        "max_value": 5,
        "label": "Self-Rated General Health",
        "description": "In general, would you say your health is (1 Excellent to 5 Poor)?",
        "choices": {"1": "Excellent", "2": "Very good", "3": "Good", "4": "Fair", "5": "Poor"},
    },
    {
        "order": 12,
        "name": "MentHlth",
        "domain_group": "H",
        "value_type": "integer",
        "min_value": 0,
        "max_value": 30,
        "label": "Poor Mental Health Days (Past 30 Days)",
        "description": "Number of days during the past 30 days when mental health was not good (0-30).",
        "choices": None,
    },
    {
        "order": 13,
        "name": "PhysHlth",
        "domain_group": "H",
        "value_type": "integer",
        "min_value": 0,
        "max_value": 30,
        "label": "Poor Physical Health Days (Past 30 Days)",
        "description": "Number of days during the past 30 days when physical health was not good (0-30).",
        "choices": None,
    },
    {
        "order": 14,
        "name": "DiffWalk",
        "domain_group": "H",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Difficulty Walking or Climbing Stairs",
        "description": "Do you have serious difficulty walking or climbing stairs?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 15,
        "name": "AnyHealthcare",
        "domain_group": "H",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Health Care Coverage",
        "description": "Do you have any kind of health care coverage (insurance, prepaid plan, etc.)?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 16,
        "name": "NoDocbcCost",
        "domain_group": "H",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Deferred Doctor Visit Due to Cost",
        "description": "Was there a time in the past 12 months when you needed a doctor but could not see one due to cost?",
        "choices": {"0": "No", "1": "Yes"},
    },
    {
        "order": 17,
        "name": "BMI",
        "domain_group": "H",
        "value_type": "integer",
        "min_value": 10,
        "max_value": 100,
        "label": "Body Mass Index (Whole Integer)",
        "description": "Integer BMI computed from height and weight rounded to nearest whole unit (10-100).",
        "choices": None,
    },
    {
        "order": 18,
        "name": "Age",
        "domain_group": "D",
        "value_type": "ordinal",
        "min_value": 1,
        "max_value": 13,
        "label": "Adult Age Bracket (18+)",
        "description": "BRFSS 13-level adult age bracket (1 = 18-24 through 13 = 80+).",
        "choices": {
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
    },
    {
        "order": 19,
        "name": "Sex",
        "domain_group": "D",
        "value_type": "binary",
        "min_value": 0,
        "max_value": 1,
        "label": "Sex",
        "description": "Respondent sex coded as 0 = Female, 1 = Male.",
        "choices": {"0": "Female", "1": "Male"},
    },
    {
        "order": 20,
        "name": "Education",
        "domain_group": "D",
        "value_type": "ordinal",
        "min_value": 1,
        "max_value": 6,
        "label": "Education Level",
        "description": "BRFSS 6-level highest grade or year of school completed (1-6).",
        "choices": {
            "1": "Never attended school or only kindergarten",
            "2": "Grades 1 through 8 (Elementary)",
            "3": "Grades 9 through 11 (Some high school)",
            "4": "Grade 12 or GED (High school graduate)",
            "5": "College 1-3 years (Some college or technical school)",
            "6": "College 4 years or more (College graduate)",
        },
    },
    {
        "order": 21,
        "name": "Income",
        "domain_group": "D",
        "value_type": "ordinal",
        "min_value": 1,
        "max_value": 8,
        "label": "Household Income Bracket",
        "description": "BRFSS 8-level annual household income category (1 = <$10,000 to 8 = >=$75,000).",
        "choices": {
            "1": "Less than $10,000",
            "2": "$10,000 to <$15,000",
            "3": "$15,000 to <$20,000",
            "4": "$20,000 to <$25,000",
            "5": "$25,000 to <$35,000",
            "6": "$35,000 to <$50,000",
            "7": "$50,000 to <$75,000",
            "8": "$75,000 or more",
        },
    },
)
