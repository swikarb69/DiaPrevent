"""Server-side eligibility enforcement aligning assessment access with Phase 4 boundaries."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import status

from app.core.exceptions import AppError
from app.db.models.auth import UserConsent, UserProfile
from app.schemas.auth import ConsentTypeLiteral, PathwayLiteral
from app.schemas.profile import EligibilityStatusOut
from app.services.auth_service import resolve_user_pathway
from app.services.consent_service import (
    REQUIRED_COACH_CONSENTS,
    REQUIRED_ML_CONSENTS,
    has_active_consent,
)

PATHWAY_GUIDANCE: dict[PathwayLiteral, str] = {
    "adult_assessment": (
        "Eligible for the experimental adult research ML assessment once privacy_policy and "
        "research_ml_disclaimer consents are accepted. Outputs are exploratory only and not "
        "a medical diagnosis."
    ),
    "pediatric_blocked": (
        "The experimental BRFSS model was developed strictly on U.S. adults (18+) and is disabled "
        "for users under 18. Guardian-supported educational lifestyle resources remain available."
    ),
    "status_clarification_educational": (
        "Because your diabetes status is currently listed as unsure, the experimental screening "
        "model is disabled. Educational guidance and encouragement to clarify your status with a "
        "healthcare professional (such as via standard HbA1c or fasting glucose testing) are active."
    ),
    "prediabetes_support": (
        "The experimental screening model is disabled for users with known prediabetes. "
        "Evidence-based educational and lifestyle support pathways remain available."
    ),
    "diagnosed_support": (
        "The experimental screening model is disabled for users with diagnosed diabetes. "
        "Educational lifestyle support and routine clinical care resources remain available."
    ),
}


@dataclass(frozen=True)
class EligibilityDecision:
    """Structured outcome of the cohort + consent eligibility check."""

    pathway: PathwayLiteral
    eligible_for_research_ml: bool
    eligible_for_ai_coach: bool
    block_reason_code: str | None
    block_message: str | None
    missing_consents: tuple[ConsentTypeLiteral, ...]
    pathway_guidance: str


def evaluate_user_eligibility(
    *,
    profile: UserProfile,
    latest_consents: dict[ConsentTypeLiteral, UserConsent | None],
) -> EligibilityDecision:
    """Compute authoritative eligibility and pathway status for a user."""
    pathway = resolve_user_pathway(
        is_adult=profile.is_adult,
        diabetes_care_status=profile.diabetes_care_status,
    )
    missing_ml_consents = tuple(
        c for c in REQUIRED_ML_CONSENTS if not has_active_consent(latest_consents, c)
    )
    eligible_for_ai_coach = all(
        has_active_consent(latest_consents, c) for c in REQUIRED_COACH_CONSENTS
    )

    block_code: str | None = None
    block_message: str | None = None

    if not profile.is_adult:
        block_code = "PEDIATRIC_ASSESSMENT_BLOCKED"
        block_message = (
            "The experimental adult BRFSS assessment is unavailable for users under 18."
        )
    elif profile.diabetes_care_status == "unsure":
        block_code = "CARE_STATUS_CLARIFICATION_REQUIRED"
        block_message = (
            "The experimental BRFSS model is disabled when diabetes care status is unsure; "
            "please clarify your status with a healthcare professional."
        )
    elif profile.diabetes_care_status == "prediabetes":
        block_code = "KNOWN_PREDIABETES_PATHWAY"
        block_message = (
            "The experimental BRFSS model is disabled for users with known prediabetes."
        )
    elif profile.diabetes_care_status.startswith("diagnosed_"):
        block_code = "DIAGNOSED_USER_PATHWAY"
        block_message = (
            "The experimental BRFSS model is disabled for users with diagnosed diabetes."
        )
    elif missing_ml_consents:
        block_code = "MISSING_REQUIRED_CONSENT"
        block_message = (
            "Active acceptance of privacy_policy and research_ml_disclaimer is required "
            "to run the experimental assessment."
        )

    return EligibilityDecision(
        pathway=pathway,
        eligible_for_research_ml=(block_code is None),
        eligible_for_ai_coach=eligible_for_ai_coach,
        block_reason_code=block_code,
        block_message=block_message,
        missing_consents=missing_ml_consents,
        pathway_guidance=PATHWAY_GUIDANCE[pathway],
    )


def build_eligibility_out(decision: EligibilityDecision) -> EligibilityStatusOut:
    """Convert internal EligibilityDecision into API response schema."""
    return EligibilityStatusOut(
        pathway=decision.pathway,
        eligible_for_research_ml=decision.eligible_for_research_ml,
        eligible_for_ai_coach=decision.eligible_for_ai_coach,
        block_reason_code=decision.block_reason_code,
        block_message=decision.block_message,
        missing_consents=list(decision.missing_consents),
        pathway_guidance=decision.pathway_guidance,
    )


def require_research_ml_eligibility(
    *,
    profile: UserProfile,
    latest_consents: dict[ConsentTypeLiteral, UserConsent | None],
) -> EligibilityDecision:
    """Enforce the adult non-diagnosed + consent gate, raising 403 AppError on block."""
    decision = evaluate_user_eligibility(profile=profile, latest_consents=latest_consents)
    if decision.eligible_for_research_ml:
        return decision

    details: dict[str, object] = {"pathway": decision.pathway}
    if decision.missing_consents:
        details["missing_consents"] = list(decision.missing_consents)

    raise AppError(
        status_code=status.HTTP_403_FORBIDDEN,
        code=decision.block_reason_code or "ASSESSMENT_FORBIDDEN",
        message=decision.block_message or "Account is not eligible for research assessment.",
        details=details,
    )


def require_coach_eligibility(
    *,
    profile: UserProfile,
    latest_consents: dict[ConsentTypeLiteral, UserConsent | None],
) -> PathwayLiteral:
    """Enforce required privacy and AI Coach consents, raising 403 AppError if absent/revoked."""
    if not has_active_consent(latest_consents, "privacy_policy"):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="MISSING_REQUIRED_CONSENT",
            message="Active acceptance of 'privacy_policy' is required.",
            details={"missing_consents": ["privacy_policy"]},
        )
    if not has_active_consent(latest_consents, "ai_coach_disclaimer"):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="MISSING_COACH_CONSENT",
            message="Active acceptance of 'ai_coach_disclaimer' is required to use the AI Health Coach.",
            details={"missing_consents": ["ai_coach_disclaimer"]},
        )
    return resolve_user_pathway(
        is_adult=profile.is_adult,
        diabetes_care_status=profile.diabetes_care_status,
    )
