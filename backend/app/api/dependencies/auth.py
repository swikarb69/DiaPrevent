"""Reusable authentication dependencies resolving current user strictly from verified JWT."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.security import TokenValidationError, decode_access_token
from app.db.models.auth import User, UserProfile
from app.db.session import get_db
from app.schemas.auth import PathwayLiteral
from app.services.consent_service import get_latest_consents_map
from app.services.eligibility_service import (
    require_coach_eligibility,
    require_research_ml_eligibility,
)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified user identity and profile resolved from Bearer JWT claims."""

    user: User
    profile: UserProfile
    token_jti: uuid.UUID


def _resolve_settings(request: Request) -> Settings:
    app_settings = getattr(request.app.state, "settings", None)
    return app_settings if isinstance(app_settings, Settings) else get_settings()


def _extract_bearer_token(authorization_header: str | None) -> str:
    if not authorization_header:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    parts = authorization_header.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message="Invalid Authorization header format.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return parts[1]


def _resolve_user_from_token(raw_token: str, *, db: Session, settings: Settings) -> AuthenticatedUser:
    try:
        claims = decode_access_token(raw_token, settings=settings)
    except TokenValidationError as exc:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Access token is invalid or expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(User, claims.user_id)
    if user is None or not user.is_active:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Access token is invalid or expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    profile = db.get(UserProfile, user.id)
    if profile is None:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Account profile is unavailable.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthenticatedUser(user=user, profile=profile, token_jti=claims.jti)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    """Require a valid Bearer access token and return the active database user."""
    raw_token = _extract_bearer_token(request.headers.get("Authorization"))
    settings = _resolve_settings(request)
    return _resolve_user_from_token(raw_token, db=db, settings=settings)


def get_optional_authenticated_user(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthenticatedUser | None:
    """Verify Bearer token if Authorization header is supplied; return None if absent."""
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return None
    raw_token = _extract_bearer_token(auth_header)
    settings = _resolve_settings(request)
    return _resolve_user_from_token(raw_token, db=db, settings=settings)


@dataclass(frozen=True)
class CoachAuthorizedUser:
    """Authenticated user authorized for AI Health Coach interaction with resolved pathway."""

    user: User
    profile: UserProfile
    token_jti: uuid.UUID
    pathway: PathwayLiteral


def get_eligible_assessment_user(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    """Enforce the authoritative adult non-diagnosed + required consent gate for ML endpoints."""
    latest_consents = get_latest_consents_map(db, user_id=current.user.id)
    require_research_ml_eligibility(profile=current.profile, latest_consents=latest_consents)
    return current


def get_coach_authorized_user(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CoachAuthorizedUser:
    """Enforce active privacy_policy and ai_coach_disclaimer consent for Coach endpoints."""
    latest_consents = get_latest_consents_map(db, user_id=current.user.id)
    pathway = require_coach_eligibility(profile=current.profile, latest_consents=latest_consents)
    return CoachAuthorizedUser(
        user=current.user,
        profile=current.profile,
        token_jti=current.token_jti,
        pathway=pathway,
    )
