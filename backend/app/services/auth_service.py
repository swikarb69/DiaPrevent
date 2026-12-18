"""Authentication business logic for user registration, login, and pathway resolution."""

from __future__ import annotations

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    PasswordPolicyError,
    hash_password,
    normalize_email,
    password_needs_rehash,
    verify_password,
)
from app.db.models.auth import User, UserConsent, UserProfile
from app.schemas.auth import AuthResponse, LoginRequest, PathwayLiteral, RegisterRequest, UserSummaryOut
from app.services.audit_service import record_audit_event
from app.services.token_service import issue_session_tokens


def resolve_user_pathway(*, is_adult: bool, diabetes_care_status: str) -> PathwayLiteral:
    """Resolve UI/API eligibility pathway strictly matching Phase 4 specifications."""
    if not is_adult:
        return "pediatric_blocked"
    if diabetes_care_status == "unsure":
        return "status_clarification_educational"
    if diabetes_care_status == "prediabetes":
        return "prediabetes_support"
    if diabetes_care_status.startswith("diagnosed_"):
        return "diagnosed_support"
    return "adult_assessment"


def build_user_summary(user: User, profile: UserProfile) -> UserSummaryOut:
    """Build safe outward user summary containing zero secret fields."""
    pathway = resolve_user_pathway(
        is_adult=profile.is_adult,
        diabetes_care_status=profile.diabetes_care_status,
    )
    return UserSummaryOut(
        id=user.id,
        email=user.email,
        is_adult=profile.is_adult,
        diabetes_care_status=profile.diabetes_care_status,
        pathway=pathway,
    )


def register_user(
    db: Session,
    *,
    payload: RegisterRequest,
    settings: Settings,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> tuple[AuthResponse, str]:
    """Register a user, profile, and explicit consents inside a single transaction.

    Never auto-grants `research_ml_disclaimer` or `ai_coach_disclaimer` consents.
    """
    normalized_email = normalize_email(str(payload.email))

    try:
        hash_candidate = hash_password(payload.password)
    except PasswordPolicyError as exc:
        raise AppError(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="WEAK_PASSWORD",
            message=str(exc),
        ) from exc

    privacy_accepted = any(
        c.consent_type == "privacy_policy" and c.accepted is True for c in payload.consents
    )
    if not privacy_accepted:
        raise AppError(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="MISSING_CONSENT",
            message="Explicit acceptance of 'privacy_policy' is required for registration.",
        )

    existing_user = db.execute(
        select(User.id).where(func.lower(User.email) == normalized_email)
    ).scalar_one_or_none()
    if existing_user is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="EMAIL_EXISTS",
            message="An account with this email address already exists.",
        )

    display_name = payload.display_name.strip() if payload.display_name else None
    if display_name == "":
        display_name = None

    user = User(
        email=normalized_email,
        password_hash=hash_candidate,
        is_active=True,
    )
    profile = UserProfile(
        user=user,
        display_name=display_name,
        is_adult=payload.is_adult_attested,
        diabetes_care_status=payload.diabetes_care_status,
    )

    try:
        db.add(user)
        db.add(profile)

        # Record ONLY explicitly submitted consents; never infer research/coach consent.
        seen_consent_types: set[str] = set()
        for item in payload.consents:
            if item.consent_type in seen_consent_types:
                raise AppError(
                    status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
                    code="DUPLICATE_CONSENT_TYPE",
                    message=f"Duplicate consent entry '{item.consent_type}' in registration request.",
                )
            seen_consent_types.add(item.consent_type)
            db.add(
                UserConsent(
                    user=user,
                    consent_type=item.consent_type,
                    policy_version=item.policy_version.strip(),
                    accepted=item.accepted,
                )
            )

        db.flush()

        access_token, expires_in, raw_refresh, session_row = issue_session_tokens(
            db,
            user_id=user.id,
            settings=settings,
            user_agent=user_agent,
        )
        record_audit_event(
            db,
            event_type="user_registered",
            status="success",
            user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            ip_hash=ip_hash,
            metadata={
                "pathway": resolve_user_pathway(
                    is_adult=profile.is_adult, diabetes_care_status=profile.diabetes_care_status
                )
            },
        )
        record_audit_event(
            db,
            event_type="session_created",
            status="success",
            user_id=user.id,
            resource_type="auth_session",
            resource_id=str(session_row.id),
            ip_hash=ip_hash,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="EMAIL_EXISTS",
            message="An account with this email address already exists.",
        ) from exc
    except Exception:
        db.rollback()
        raise

    response = AuthResponse(
        user=build_user_summary(user, profile),
        access_token=access_token,
        expires_in_sec=expires_in,
    )
    return response, raw_refresh


def login_user(
    db: Session,
    *,
    payload: LoginRequest,
    settings: Settings,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> tuple[AuthResponse, str]:
    """Verify credentials safely with constant-work dummy verification and generic failures."""
    normalized_email = normalize_email(str(payload.email))
    user = db.execute(select(User).where(func.lower(User.email) == normalized_email)).scalar_one_or_none()

    if user is None:
        # Equalize Argon2id work to prevent account existence timing leaks.
        verify_password(payload.password, DUMMY_PASSWORD_HASH)
        record_audit_event(
            db,
            event_type="login_failed",
            status="invalid_credentials",
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
        )

    if not verify_password(payload.password, user.password_hash):
        record_audit_event(
            db,
            event_type="login_failed",
            status="invalid_credentials",
            user_id=user.id,
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
        )

    if not user.is_active:
        record_audit_event(
            db,
            event_type="login_failed",
            status="inactive_account",
            user_id=user.id,
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
        )

    profile = db.get(UserProfile, user.id)
    if profile is None:
        raise AppError(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="PROFILE_MISSING",
            message="Account configuration is incomplete.",
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    access_token, expires_in, raw_refresh, session_row = issue_session_tokens(
        db,
        user_id=user.id,
        settings=settings,
        user_agent=user_agent,
    )
    record_audit_event(
        db,
        event_type="login_succeeded",
        status="success",
        user_id=user.id,
        resource_type="auth_session",
        resource_id=str(session_row.id),
        ip_hash=ip_hash,
    )
    db.commit()

    response = AuthResponse(
        user=build_user_summary(user, profile),
        access_token=access_token,
        expires_in_sec=expires_in,
    )
    return response, raw_refresh
