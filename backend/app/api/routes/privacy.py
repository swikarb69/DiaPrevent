"""Privacy, consent ledger, export, and account deletion routes (`api_design.md` Section 6)."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.dependencies.auth import AuthenticatedUser, get_current_user
from app.core.config import Settings, get_settings
from app.core.rate_limit import extract_client_ip
from app.core.security import hash_ip_address
from app.db.session import get_db
from app.schemas.privacy import (
    AccountDeleteRequest,
    ConsentCreateRequest,
    ConsentListOut,
    ConsentRecordOut,
    DataExportOut,
)
from app.services.consent_service import (
    build_consent_record_out,
    get_latest_consents_map,
    list_consent_history,
    record_user_consent,
)
from app.services.profile_service import delete_user_account, export_user_data

router = APIRouter(prefix="/privacy", tags=["Privacy & Consents"])


def _resolve_settings(request: Request) -> Settings:
    app_settings = getattr(request.app.state, "settings", None)
    return app_settings if isinstance(app_settings, Settings) else get_settings()


@router.get(
    "/consents",
    response_model=ConsentListOut,
    status_code=status.HTTP_200_OK,
    summary="List latest effective consents and full chronological consent ledger",
)
def get_consents(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConsentListOut:
    """Return latest per-type consent status and complete historical ledger."""
    history = list_consent_history(db, user_id=current.user.id)
    latest_map = get_latest_consents_map(db, user_id=current.user.id)
    return ConsentListOut(
        latest={
            ctype: build_consent_record_out(row) if row is not None else None
            for ctype, row in latest_map.items()
        },
        history=[build_consent_record_out(row) for row in history],
    )


@router.post(
    "/consents",
    response_model=ConsentRecordOut,
    status_code=status.HTTP_201_CREATED,
    summary="Record explicit consent acceptance or revocation",
)
def create_consent(
    payload: ConsentCreateRequest,
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConsentRecordOut:
    """Append a new versioned consent record for the authenticated user."""
    client_ip = extract_client_ip(request)
    row = record_user_consent(
        db,
        user_id=current.user.id,
        consent_type=payload.consent_type,
        policy_version=payload.policy_version,
        accepted=payload.accepted,
        ip_hash=hash_ip_address(client_ip),
    )
    return build_consent_record_out(row)


@router.get(
    "/export",
    response_model=DataExportOut,
    status_code=status.HTTP_200_OK,
    summary="Download JSON export of user account, profile, consents, assessments, and coach logs",
)
def get_privacy_export(
    request: Request,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Return a clean JSON download excluding all password hashes and token secrets."""
    client_ip = extract_client_ip(request)
    export_payload = export_user_data(
        db,
        user=current.user,
        profile=current.profile,
        ip_hash=hash_ip_address(client_ip),
    )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=export_payload.model_dump(mode="json"),
        headers={"Content-Disposition": 'attachment; filename="diaprevent-data-export.json"'},
    )


@router.delete(
    "/account",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Re-authenticate password and irreversibly delete user account and health data",
)
def remove_account(
    request: Request,
    response: Response,
    payload: AccountDeleteRequest = Body(...),
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Verify current password, purge user data, retain anonymized audit trail, and clear cookie."""
    settings = _resolve_settings(request)
    client_ip = extract_client_ip(request)
    delete_user_account(
        db,
        user=current.user,
        payload=payload,
        ip_hash=hash_ip_address(client_ip),
    )
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        httponly=True,
        secure=bool(settings.COOKIE_SECURE),
        samesite="lax",
        path=f"{settings.API_V1_PREFIX}/auth",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
