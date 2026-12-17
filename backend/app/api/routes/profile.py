"""User profile API routes matching `docs/architecture/api_design.md` Section 3."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import AuthenticatedUser, get_current_user
from app.core.rate_limit import extract_client_ip
from app.core.security import hash_ip_address
from app.db.session import get_db
from app.schemas.profile import ProfileOut, ProfileUpdateRequest
from app.services.profile_service import build_profile_out, update_user_profile

router = APIRouter(prefix="/profile", tags=["Profile"])


@router.get(
    "",
    response_model=ProfileOut,
    status_code=status.HTTP_200_OK,
    summary="Fetch authenticated user profile, pathway, consents, and eligibility status",
)
def get_profile(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    """Return profile preferences, latest consent states, and authoritative server eligibility."""
    return build_profile_out(db, user=current.user, profile=current.profile)


@router.patch(
    "",
    response_model=ProfileOut,
    status_code=status.HTTP_200_OK,
    summary="Update display name, preferred units, diabetes care status, and survey defaults",
)
def patch_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    """Apply validated partial profile updates and recompute user pathway/eligibility."""
    client_ip = extract_client_ip(request)
    return update_user_profile(
        db,
        user=current.user,
        profile=current.profile,
        payload=payload,
        ip_hash=hash_ip_address(client_ip),
    )
