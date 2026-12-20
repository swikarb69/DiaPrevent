"""Authentication API routes matching `docs/architecture/api_design.md` Section 2."""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import AuthenticatedUser, get_optional_authenticated_user
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import enforce_rate_limit, extract_client_ip
from app.core.security import hash_ip_address, normalize_email
from app.db.session import get_db
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetConfirmResponse,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    RegisterRequest,
)
from app.services.auth_service import login_user, register_user
from app.services.password_reset_service import (
    EmailTransport,
    build_email_sink,
    confirm_password_reset,
    request_password_reset,
)
from app.services.token_service import logout_session, rotate_refresh_session

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _resolve_settings(request: Request) -> Settings:
    app_settings = getattr(request.app.state, "settings", None)
    return app_settings if isinstance(app_settings, Settings) else get_settings()


def _resolve_email_sink(request: Request, settings: Settings) -> EmailTransport:
    sink = getattr(request.app.state, "email_sink", None)
    if sink is not None:
        return sink
    return build_email_sink(settings)


def _refresh_cookie_path(settings: Settings) -> str:
    return f"{settings.API_V1_PREFIX}/auth"


def _set_refresh_cookie(response: Response, *, raw_token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=bool(settings.COOKIE_SECURE),
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=_refresh_cookie_path(settings),
    )


def _clear_refresh_cookie(response: Response, *, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        httponly=True,
        secure=bool(settings.COOKIE_SECURE),
        samesite="lax",
        path=_refresh_cookie_path(settings),
    )


def _verify_cookie_csrf_origin(request: Request, *, settings: Settings) -> None:
    """Enforce Origin/Referer allowlist on cookie-authenticated endpoints."""
    allowed = set(settings.CORS_ALLOWED_ORIGINS)
    if "*" in allowed:
        return
    if settings.FRONTEND_BASE_URL:
        allowed.add(settings.FRONTEND_BASE_URL.rstrip("/"))

    origin = request.headers.get("Origin")
    if origin:
        cleaned = origin.strip().rstrip("/")
        if cleaned not in allowed:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="CSRF_ORIGIN_MISMATCH",
                message="Cross-origin cookie request is not permitted.",
            )
        return

    referer = request.headers.get("Referer")
    if referer:
        parts = urlsplit(referer.strip())
        if not parts.scheme or not parts.netloc:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="CSRF_ORIGIN_MISMATCH",
                message="Malformed Referer header on cookie-authenticated request.",
            )
        referer_origin = f"{parts.scheme}://{parts.netloc}"
        if referer_origin not in allowed:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="CSRF_ORIGIN_MISMATCH",
                message="Cross-origin cookie request is not permitted.",
            )
        return

    if settings.APP_ENV in ("staging", "production"):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="CSRF_ORIGIN_MISMATCH",
            message="Missing Origin or Referer header on cookie-authenticated request.",
        )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register user, onboarding profile, and explicit consents",
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Create a user account atomically and issue initial session tokens."""
    settings = _resolve_settings(request)
    client_ip = extract_client_ip(request)
    enforce_rate_limit(
        request,
        bucket="auth_register",
        key=client_ip,
        max_requests=settings.AUTH_REGISTER_RATE_LIMIT_PER_MINUTE,
    )
    auth_response, raw_refresh = register_user(
        db,
        payload=payload,
        settings=settings,
        user_agent=request.headers.get("User-Agent"),
        ip_hash=hash_ip_address(client_ip),
    )
    _set_refresh_cookie(response, raw_token=raw_refresh, settings=settings)
    return auth_response


@router.post(
    "/login",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user credentials and issue tokens",
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Verify email/password via Argon2id and return Bearer access token + refresh cookie."""
    settings = _resolve_settings(request)
    client_ip = extract_client_ip(request)
    enforce_rate_limit(
        request,
        bucket="auth_login_ip",
        key=client_ip,
        max_requests=settings.AUTH_LOGIN_RATE_LIMIT_PER_MINUTE,
    )
    enforce_rate_limit(
        request,
        bucket="auth_login_email",
        key=normalize_email(str(payload.email)),
        max_requests=settings.AUTH_LOGIN_RATE_LIMIT_PER_MINUTE,
    )
    auth_response, raw_refresh = login_user(
        db,
        payload=payload,
        settings=settings,
        user_agent=request.headers.get("User-Agent"),
        ip_hash=hash_ip_address(client_ip),
    )
    _set_refresh_cookie(response, raw_token=raw_refresh, settings=settings)
    return auth_response


@router.post(
    "/refresh",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate HttpOnly refresh cookie and issue a new access token",
)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Rotate refresh session atomically; revokes entire token family on reuse."""
    settings = _resolve_settings(request)
    _verify_cookie_csrf_origin(request, settings=settings)

    client_ip = extract_client_ip(request)
    enforce_rate_limit(
        request,
        bucket="auth_refresh_ip",
        key=client_ip,
        max_requests=settings.AUTH_REFRESH_RATE_LIMIT_PER_MINUTE,
    )
    raw_cookie = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    try:
        user, access_token, expires_in, new_raw_refresh = rotate_refresh_session(
            db,
            raw_refresh_token=raw_cookie,
            settings=settings,
            user_agent=request.headers.get("User-Agent"),
            ip_hash=hash_ip_address(client_ip),
        )
    except AppError:
        _clear_refresh_cookie(response, settings=settings)
        raise

    from app.db.models.auth import UserProfile
    from app.services.auth_service import build_user_summary

    profile = db.get(UserProfile, user.id)
    if profile is None:
        _clear_refresh_cookie(response, settings=settings)
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_REVOKED_OR_EXPIRED",
            message="Refresh token is missing, invalid, expired, or revoked.",
        )

    _set_refresh_cookie(response, raw_token=new_raw_refresh, settings=settings)
    return AuthResponse(
        user=build_user_summary(user, profile),
        access_token=access_token,
        expires_in_sec=expires_in,
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke active refresh session and clear refresh cookie",
)
def logout(
    request: Request,
    current_user: AuthenticatedUser | None = Depends(get_optional_authenticated_user),
    db: Session = Depends(get_db),
) -> Response:
    """Revoke refresh session idempotently and clear the refresh cookie."""
    settings = _resolve_settings(request)
    _verify_cookie_csrf_origin(request, settings=settings)

    raw_cookie = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    client_ip = extract_client_ip(request)
    logout_session(
        db,
        raw_refresh_token=raw_cookie,
        authenticated_user_id=current_user.user.id if current_user is not None else None,
        ip_hash=hash_ip_address(client_ip),
    )

    resp = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_refresh_cookie(resp, settings=settings)
    return resp


@router.post(
    "/password-reset/request",
    response_model=PasswordResetRequestResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Request a single-use password reset token",
)
def password_reset_request(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PasswordResetRequestResponse:
    """Issue a hashed 15-minute reset token if account exists; always returns generic 202."""
    settings = _resolve_settings(request)
    client_ip = extract_client_ip(request)
    enforce_rate_limit(
        request,
        bucket="auth_reset_ip",
        key=client_ip,
        max_requests=settings.AUTH_RESET_RATE_LIMIT_PER_MINUTE,
    )
    enforce_rate_limit(
        request,
        bucket="auth_reset_email",
        key=normalize_email(str(payload.email)),
        max_requests=settings.AUTH_RESET_RATE_LIMIT_PER_MINUTE,
    )
    sink = _resolve_email_sink(request, settings)
    msg = request_password_reset(
        db,
        email=str(payload.email),
        settings=settings,
        email_sink=sink,
        ip_hash=hash_ip_address(client_ip),
    )
    return PasswordResetRequestResponse(message=msg)


@router.post(
    "/password-reset/confirm",
    response_model=PasswordResetConfirmResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify single-use reset token, update Argon2id password, and revoke sessions",
)
def password_reset_confirm(
    payload: PasswordResetConfirmRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> PasswordResetConfirmResponse:
    """Consume single-use reset token atomically, replace password, and revoke sessions."""
    settings = _resolve_settings(request)
    client_ip = extract_client_ip(request)
    enforce_rate_limit(
        request,
        bucket="auth_reset_confirm_ip",
        key=client_ip,
        max_requests=settings.AUTH_RESET_RATE_LIMIT_PER_MINUTE,
    )
    msg = confirm_password_reset(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
        ip_hash=hash_ip_address(client_ip),
    )
    _clear_refresh_cookie(response, settings=settings)
    return PasswordResetConfirmResponse(message=msg)
