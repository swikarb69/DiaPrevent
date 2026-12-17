"""Research ML diabetes-status assessment endpoints (`docs/architecture/api_design.md` Section 4)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    AuthenticatedUser,
    get_current_user,
    get_eligible_assessment_user,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import enforce_rate_limit, extract_client_ip
from app.core.security import hash_ip_address
from app.db.session import get_db
from app.schemas.assessments import (
    AssessmentCreateRequest,
    AssessmentCreateResponse,
    AssessmentDetailOut,
    AssessmentListResponse,
    AssessmentSchemaResponse,
)
from app.services.assessment_service import (
    create_and_evaluate_assessment,
    get_assessment_schema_response,
    get_user_assessment_detail,
    list_user_assessments,
)
from app.services.ml_service import MLInferenceService

router = APIRouter(prefix="/assessments", tags=["Assessments"])


def _resolve_settings(request: Request) -> Settings:
    app_settings = getattr(request.app.state, "settings", None)
    return app_settings if isinstance(app_settings, Settings) else get_settings()


def _resolve_ml_service(request: Request) -> MLInferenceService:
    ml_service = getattr(request.app.state, "ml_service", None)
    if not isinstance(ml_service, MLInferenceService):
        raise AppError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="MODEL_ARTIFACT_UNAVAILABLE",
            message="Research ML inference service is not initialized.",
        )
    return ml_service


@router.get(
    "/schema",
    response_model=AssessmentSchemaResponse,
    status_code=status.HTTP_200_OK,
    summary="Return ordered 21-feature BRFSS schema, bounds, and research limitations",
)
def get_assessment_schema(
    _current: AuthenticatedUser = Depends(get_current_user),
) -> AssessmentSchemaResponse:
    """Expose ordered 21-feature metadata and domain bounds for the research intake form."""
    return get_assessment_schema_response()


@router.post(
    "",
    response_model=AssessmentCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit 21 BRFSS survey inputs for experimental research classification",
)
def submit_assessment(
    payload: AssessmentCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_eligible_assessment_user),
    db: Session = Depends(get_db),
) -> AssessmentCreateResponse:
    """Enforce eligibility gate, rate limit, verified ML inference, and return categorical tier."""
    settings = _resolve_settings(request)
    enforce_rate_limit(
        request,
        bucket="assessments_create",
        key=str(current.user.id),
        max_requests=settings.ASSESSMENT_RATE_LIMIT_PER_HOUR,
        window_seconds=3600,
    )
    ml_service = _resolve_ml_service(request)
    client_ip = extract_client_ip(request)
    return create_and_evaluate_assessment(
        db,
        user=current.user,
        ml_service=ml_service,
        payload=payload,
        ip_hash=hash_ip_address(client_ip),
    )


@router.get(
    "",
    response_model=AssessmentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List paginated assessment history for the authenticated user",
)
def get_assessments(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssessmentListResponse:
    """Return owner-scoped paginated research assessment history."""
    return list_user_assessments(db, user_id=current.user.id, limit=limit, offset=offset)


@router.get(
    "/{assessment_id}",
    response_model=AssessmentDetailOut,
    status_code=status.HTTP_200_OK,
    summary="Inspect saved assessment inputs, qualified categorical result, and SHAP drivers",
)
def get_assessment_detail(
    assessment_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssessmentDetailOut:
    """Return owner-scoped assessment detail or 404 NOT_FOUND without leaking existence."""
    return get_user_assessment_detail(db, user_id=current.user.id, assessment_id=assessment_id)
