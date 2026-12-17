"""Dashboard summary route (`docs/architecture/api_design.md` Section 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import AuthenticatedUser, get_current_user
from app.db.session import get_db
from app.schemas.assessments import DashboardSummaryOut
from app.services.assessment_service import build_dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummaryOut,
    status_code=status.HTTP_200_OK,
    summary="Fetch pathway status, latest qualified assessment tier, and educational notices",
)
def get_dashboard_summary(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardSummaryOut:
    """Return honest aggregated dashboard data with explicit empty states when unassessed."""
    return build_dashboard_summary(db, user=current.user, profile=current.profile)
