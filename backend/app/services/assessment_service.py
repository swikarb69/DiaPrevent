"""Assessment persistence, qualified result formatting, history, and dashboard summary."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.db.models.assessment import Assessment, AssessmentResult
from app.db.models.auth import User, UserProfile
from app.schemas.assessments import (
    FEATURE_DOMAIN_GROUP,
    FEATURE_SCHEMA_DEFINITIONS,
    AssessmentCreateRequest,
    AssessmentCreateResponse,
    AssessmentDetailOut,
    AssessmentHistoryItemOut,
    AssessmentListResponse,
    AssessmentResultOut,
    AssessmentSchemaResponse,
    DashboardSummaryOut,
    FeatureSchemaItemOut,
    ResearchOperatingPointsOut,
    ResultTierLiteral,
    ShapExplanationOut,
    ShapFactorOut,
)
from app.services.audit_service import record_audit_event
from app.services.consent_service import get_latest_consents_map, has_active_consent
from app.services.eligibility_service import evaluate_user_eligibility
from app.services.ml_service import (
    PRIMARY_CONFIG_ID,
    PRIMARY_EXPERIMENT_ID,
    PRIMARY_MODEL_FAMILY,
    PROTOCOL_VERSION,
    RESULT_TIER_LABELS,
    MLInferenceService,
)

COMBINED_CLASS_EXPLANATION = (
    "Positive predictions in the training dataset (Diabetes_binary = 1) combine self-reported "
    "prediabetes and diabetes among U.S. adults."
)
NON_REASSURANCE_NOTICE = (
    "Even a result below research operating points does not rule out prediabetes or diabetes "
    "(1,322 of 5,291 positive test observations in Phase 3 fell below tau_screen=0.16); only "
    "clinical laboratory testing (such as HbA1c or fasting plasma glucose) can evaluate clinical status."
)
CALIBRATION_AND_UNCERTAINTY_NOTE = (
    "Cross-sectional BRFSS 2014 adult dataset (13.93% positive rate; ~32.4% PPV at tau_screen=0.16 "
    "and ~38.0% PPV at tau_f1=0.23 on held-out Phase 3 test data). This model is experimental and not clinically validated."
)
LIMITATIONS_DISCLAIMER = (
    "Experimental research output only — not a personal diabetes-risk score, clinical diagnosis, "
    "or future-onset prediction."
)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_assessment_schema_response() -> AssessmentSchemaResponse:
    """Return exact 21-feature ordered intake schema and scientific boundary summary."""
    return AssessmentSchemaResponse(
        experiment_id=PRIMARY_EXPERIMENT_ID,
        model_family=PRIMARY_MODEL_FAMILY,
        config_id=PRIMARY_CONFIG_ID,
        protocol_version=PROTOCOL_VERSION,
        num_features=len(FEATURE_SCHEMA_DEFINITIONS),
        features=[FeatureSchemaItemOut(**item) for item in FEATURE_SCHEMA_DEFINITIONS],
        limitations_summary=(
            f"{COMBINED_CLASS_EXPLANATION} {NON_REASSURANCE_NOTICE} {LIMITATIONS_DISCLAIMER}"
        ),
    )


def _build_shap_out_from_saved(result_row: AssessmentResult) -> ShapExplanationOut | None:
    if (
        result_row.shap_base_value is None
        or result_row.shap_contributions_json is None
        or not isinstance(result_row.shap_contributions_json, dict)
    ):
        return None

    items = [
        (str(feat), float(val))
        for feat, val in result_row.shap_contributions_json.items()
        if str(feat) in FEATURE_DOMAIN_GROUP
    ]
    pos_factors = sorted(
        [(f, v) for f, v in items if v > 0],
        key=lambda x: (-x[1], x[0]),
    )[:5]
    neg_factors = sorted(
        [(f, v) for f, v in items if v < 0],
        key=lambda x: (x[1], x[0]),
    )[:5]

    return ShapExplanationOut(
        output_scale="log_odds_raw",
        base_value=round(float(result_row.shap_base_value), 6),
        top_positive_factors=[
            ShapFactorOut(
                feature=feat,
                domain_group=FEATURE_DOMAIN_GROUP[feat],
                shap_value=round(val, 6),
            )
            for feat, val in pos_factors
        ],
        top_negative_factors=[
            ShapFactorOut(
                feature=feat,
                domain_group=FEATURE_DOMAIN_GROUP[feat],
                shap_value=round(val, 6),
            )
            for feat, val in neg_factors
        ],
        caveat=(
            "SHAP values explain statistical weights inside the Phase 3 XGBoost "
            "survey model on the log-odds scale—not medical causation."
        ),
    )


def build_result_out_from_orm(
    result_row: AssessmentResult,
    *,
    experiment_id: str,
    shap_override: ShapExplanationOut | None = None,
) -> AssessmentResultOut:
    """Serialize an AssessmentResult ORM row with exact persisted `research_model_output`."""
    tier: ResultTierLiteral = result_row.result_tier  # type: ignore[assignment]
    shap_out = shap_override if shap_override is not None else _build_shap_out_from_saved(result_row)
    return AssessmentResultOut(
        model_family=result_row.model_family,
        config_id=result_row.config_id,
        experiment_id=experiment_id,
        protocol_version=result_row.protocol_version,
        artifact_sha256=result_row.artifact_sha256,
        research_model_output=float(result_row.predicted_probability),
        result_tier=tier,
        result_tier_label=RESULT_TIER_LABELS[tier],
        meets_screening_operating_point=result_row.meets_screening_operating_point,
        meets_f1_operating_point=result_row.meets_f1_operating_point,
        research_operating_points=ResearchOperatingPointsOut(
            tau_screen=float(result_row.tau_screen),
            tau_f1=float(result_row.tau_f1),
            classification_note=(
                "Research operating points selected on Phase 3 validation data—not clinical diagnostic thresholds."
            ),
        ),
        combined_class_explanation=COMBINED_CLASS_EXPLANATION,
        non_reassurance_notice=NON_REASSURANCE_NOTICE,
        calibration_and_uncertainty_note=CALIBRATION_AND_UNCERTAINTY_NOTE,
        shap_explanation=shap_out,
        disclaimer=LIMITATIONS_DISCLAIMER,
    )


def create_and_evaluate_assessment(
    db: Session,
    *,
    user: User,
    ml_service: MLInferenceService,
    payload: AssessmentCreateRequest,
    ip_hash: str | None = None,
) -> AssessmentCreateResponse:
    """Validate inputs, run verified ML inference + SHAP, persist snapshot, and return qualified tier."""
    ordered_inputs = payload.inputs.to_ordered_dict()
    outcome = ml_service.predict_and_explain(
        ordered_inputs,
        include_local_shap=payload.include_local_shap,
    )

    assessment = Assessment(
        user_id=user.id,
        experiment_id=outcome.experiment_id,
        inputs_json=ordered_inputs,
        height_cm=Decimal(str(round(payload.height_cm, 1))) if payload.height_cm is not None else None,
        weight_kg=Decimal(str(round(payload.weight_kg, 1))) if payload.weight_kg is not None else None,
        bmi_used=ordered_inputs["BMI"],
        age_bracket=ordered_inputs["Age"],
        gen_hlth=ordered_inputs["GenHlth"],
    )
    db.add(assessment)
    db.flush()

    result_row = AssessmentResult(
        assessment_id=assessment.id,
        user_id=user.id,
        model_family=outcome.model_family,
        config_id=outcome.config_id,
        artifact_sha256=outcome.artifact_sha256,
        protocol_version=outcome.protocol_version,
        predicted_probability=outcome.predicted_probability,
        tau_screen=Decimal(f"{outcome.tau_screen:.2f}"),
        tau_f1=Decimal(f"{outcome.tau_f1:.2f}"),
        meets_screening_operating_point=outcome.meets_screening_operating_point,
        meets_f1_operating_point=outcome.meets_f1_operating_point,
        result_tier=outcome.result_tier,
        limitations_note=LIMITATIONS_DISCLAIMER,
        shap_base_value=outcome.shap_base_value,
        shap_output_scale=outcome.shap_output_scale,
        shap_contributions_json=outcome.shap_contributions,
    )
    db.add(result_row)
    db.flush()

    record_audit_event(
        db,
        event_type="assessment_created",
        status="success",
        user_id=user.id,
        resource_type="assessment",
        resource_id=str(assessment.id),
        ip_hash=ip_hash,
        metadata={
            "experiment_id": outcome.experiment_id,
            "model_family": outcome.model_family,
            "result_tier": outcome.result_tier,
            "shap_included": outcome.shap_explanation is not None,
        },
    )
    db.commit()
    db.refresh(assessment)
    db.refresh(result_row)

    result_out = build_result_out_from_orm(
        result_row,
        experiment_id=assessment.experiment_id,
        shap_override=outcome.shap_explanation,
    )
    return AssessmentCreateResponse(
        assessment_id=assessment.id,
        created_at=_as_utc(assessment.created_at),
        result=result_out,
    )


def _to_history_item(assessment: Assessment, result_row: AssessmentResult) -> AssessmentHistoryItemOut:
    tier: ResultTierLiteral = result_row.result_tier  # type: ignore[assignment]
    return AssessmentHistoryItemOut(
        assessment_id=assessment.id,
        created_at=_as_utc(assessment.created_at),
        experiment_id=assessment.experiment_id,
        bmi_used=assessment.bmi_used,
        age_bracket=assessment.age_bracket,
        gen_hlth=assessment.gen_hlth,
        result_tier=tier,
        result_tier_label=RESULT_TIER_LABELS[tier],
        meets_screening_operating_point=result_row.meets_screening_operating_point,
        meets_f1_operating_point=result_row.meets_f1_operating_point,
    )


def list_user_assessments(
    db: Session,
    *,
    user_id: uuid.UUID,
    limit: int = 20,
    offset: int = 0,
) -> AssessmentListResponse:
    """Return paginated owner-scoped assessment history ordered newest-first."""
    total = int(
        db.execute(
            select(func.count()).select_from(Assessment).where(Assessment.user_id == user_id)
        ).scalar_one()
    )
    rows = list(
        db.execute(
            select(Assessment)
            .where(Assessment.user_id == user_id)
            .options(selectinload(Assessment.results))
            .order_by(desc(Assessment.created_at), desc(Assessment.id))
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    items: list[AssessmentHistoryItemOut] = []
    for item in rows:
        if item.results:
            items.append(_to_history_item(item, item.results[0]))

    return AssessmentListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def get_user_assessment_detail(
    db: Session,
    *,
    user_id: uuid.UUID,
    assessment_id: uuid.UUID,
) -> AssessmentDetailOut:
    """Fetch a single assessment strictly owned by `user_id` or raise 404 NOT_FOUND."""
    assessment = db.execute(
        select(Assessment)
        .where(Assessment.id == assessment_id, Assessment.user_id == user_id)
        .options(selectinload(Assessment.results))
    ).scalar_one_or_none()
    if assessment is None or not assessment.results:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Assessment record was not found.",
        )

    result_row = assessment.results[0]
    return AssessmentDetailOut(
        assessment_id=assessment.id,
        created_at=_as_utc(assessment.created_at),
        experiment_id=assessment.experiment_id,
        height_cm=float(assessment.height_cm) if assessment.height_cm is not None else None,
        weight_kg=float(assessment.weight_kg) if assessment.weight_kg is not None else None,
        bmi_used=assessment.bmi_used,
        age_bracket=assessment.age_bracket,
        gen_hlth=assessment.gen_hlth,
        inputs={str(k): int(v) for k, v in assessment.inputs_json.items()},
        result=build_result_out_from_orm(result_row, experiment_id=assessment.experiment_id),
    )


def build_dashboard_summary(
    db: Session,
    *,
    user: User,
    profile: UserProfile,
) -> DashboardSummaryOut:
    """Return honest user dashboard summary with zero fabricated metrics when empty."""
    latest_consents = get_latest_consents_map(db, user_id=user.id)
    decision = evaluate_user_eligibility(profile=profile, latest_consents=latest_consents)
    history = list_user_assessments(db, user_id=user.id, limit=5, offset=0)

    notices: list[str] = [decision.pathway_guidance]
    if decision.pathway == "adult_assessment":
        notices.append(LIMITATIONS_DISCLAIMER)
        if not decision.eligible_for_research_ml:
            notices.append(
                "Accept the research ML disclaimer consent in Privacy & Consents before running an assessment."
            )
    else:
        notices.append(
            "Only qualified clinical testing (e.g., HbA1c or fasting plasma glucose) can confirm or evaluate diabetes status."
        )

    return DashboardSummaryOut(
        pathway=decision.pathway,
        diabetes_care_status=profile.diabetes_care_status,
        is_adult=profile.is_adult,
        onboarding_complete=has_active_consent(latest_consents, "privacy_policy"),
        eligible_for_research_ml=decision.eligible_for_research_ml,
        eligible_for_ai_coach=decision.eligible_for_ai_coach,
        total_assessments=history.total,
        latest_assessment=history.items[0] if history.items else None,
        recent_assessments=history.items,
        educational_notices=notices,
        secondary_extensions_enabled=False,
    )
