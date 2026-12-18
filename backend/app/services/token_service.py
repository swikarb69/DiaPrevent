"""Refresh-token session issuance, atomic rotation, reuse detection, and revocation."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, cast

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_token_sha256,
)
from app.db.models.auth import AuthSession, User
from app.services.audit_service import record_audit_event


def _as_utc(dt: datetime) -> datetime:
    """Normalize SQLite naive datetimes or aware timestamps to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sanitize_user_agent(user_agent: str | None) -> str | None:
    if not user_agent:
        return None
    cleaned = " ".join(user_agent.split())
    return cleaned[:255] if cleaned else None


def issue_session_tokens(
    db: Session,
    *,
    user_id: uuid.UUID,
    settings: Settings,
    user_agent: str | None = None,
    token_family_id: uuid.UUID | None = None,
) -> tuple[str, int, str, AuthSession]:
    """Create a new refresh-session record (hashed) alongside a signed Bearer access token."""
    now = datetime.now(timezone.utc)
    family_id = token_family_id if token_family_id is not None else uuid.uuid4()
    raw_refresh_token = generate_opaque_token(32)
    refresh_hash = hash_token_sha256(raw_refresh_token)
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    session_row = AuthSession(
        user_id=user_id,
        token_family_id=family_id,
        refresh_token_hash=refresh_hash,
        user_agent_summary=_sanitize_user_agent(user_agent),
        expires_at=expires_at,
        revoked_at=None,
    )
    db.add(session_row)
    db.flush()

    access_token, expires_in = create_access_token(user_id=user_id, settings=settings)
    return access_token, expires_in, raw_refresh_token, session_row


def revoke_token_family(
    db: Session,
    *,
    token_family_id: uuid.UUID,
    revoked_at: datetime | None = None,
) -> int:
    """Revoke every unrevoked session belonging to a compromised token family."""
    ts = revoked_at or datetime.now(timezone.utc)
    stmt = (
        update(AuthSession)
        .where(
            AuthSession.token_family_id == token_family_id,
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=ts)
        .execution_options(synchronize_session=False)
    )
    result = cast(CursorResult[Any], db.execute(stmt))
    return int(result.rowcount or 0)


def revoke_all_user_sessions(
    db: Session,
    *,
    user_id: uuid.UUID,
    revoked_at: datetime | None = None,
) -> int:
    """Revoke all active refresh sessions for a user (used on password reset)."""
    ts = revoked_at or datetime.now(timezone.utc)
    stmt = (
        update(AuthSession)
        .where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=ts)
        .execution_options(synchronize_session=False)
    )
    result = cast(CursorResult[Any], db.execute(stmt))
    return int(result.rowcount or 0)


def rotate_refresh_session(
    db: Session,
    *,
    raw_refresh_token: str | None,
    settings: Settings,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> tuple[User, str, int, str]:
    """Validate and atomically rotate a refresh token, revoking the family on reuse."""
    if not raw_refresh_token:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_REVOKED_OR_EXPIRED",
            message="Refresh token is missing, invalid, expired, or revoked.",
        )

    now = datetime.now(timezone.utc)
    token_hash = hash_token_sha256(raw_refresh_token)
    session_row = db.execute(
        select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
    ).scalar_one_or_none()

    if session_row is None:
        record_audit_event(
            db,
            event_type="refresh_failed",
            status="invalid_token",
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_REVOKED_OR_EXPIRED",
            message="Refresh token is missing, invalid, expired, or revoked.",
        )

    if session_row.revoked_at is not None:
        revoked_count = revoke_token_family(db, token_family_id=session_row.token_family_id, revoked_at=now)
        record_audit_event(
            db,
            event_type="refresh_token_reuse_detected",
            status="family_revoked",
            user_id=session_row.user_id,
            resource_type="auth_session",
            resource_id=str(session_row.token_family_id),
            ip_hash=ip_hash,
            metadata={"revoked_sessions": revoked_count},
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_REVOKED_OR_EXPIRED",
            message="Refresh token is missing, invalid, expired, or revoked.",
        )

    if _as_utc(session_row.expires_at) <= now:
        session_row.revoked_at = now
        record_audit_event(
            db,
            event_type="refresh_failed",
            status="expired",
            user_id=session_row.user_id,
            resource_type="auth_session",
            resource_id=str(session_row.id),
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_REVOKED_OR_EXPIRED",
            message="Refresh token is missing, invalid, expired, or revoked.",
        )

    user = db.get(User, session_row.user_id)
    if user is None or not user.is_active:
        revoke_token_family(db, token_family_id=session_row.token_family_id, revoked_at=now)
        record_audit_event(
            db,
            event_type="refresh_failed",
            status="inactive_user",
            user_id=session_row.user_id,
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_REVOKED_OR_EXPIRED",
            message="Refresh token is missing, invalid, expired, or revoked.",
        )

    # Atomic compare-and-revoke guard prevents two concurrent refresh requests reusing one token.
    atomic_revoke = (
        update(AuthSession)
        .where(
            AuthSession.id == session_row.id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
        .values(revoked_at=now)
        .execution_options(synchronize_session=False)
    )
    res = cast(CursorResult[Any], db.execute(atomic_revoke))
    if int(res.rowcount or 0) != 1:
        revoke_token_family(db, token_family_id=session_row.token_family_id, revoked_at=now)
        record_audit_event(
            db,
            event_type="refresh_token_reuse_detected",
            status="concurrent_race_revoked",
            user_id=session_row.user_id,
            resource_type="auth_session",
            resource_id=str(session_row.token_family_id),
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="TOKEN_REVOKED_OR_EXPIRED",
            message="Refresh token is missing, invalid, expired, or revoked.",
        )

    access_token, expires_in, new_raw_refresh, new_session = issue_session_tokens(
        db,
        user_id=user.id,
        settings=settings,
        user_agent=user_agent,
        token_family_id=session_row.token_family_id,
    )
    record_audit_event(
        db,
        event_type="refresh_token_rotated",
        status="success",
        user_id=user.id,
        resource_type="auth_session",
        resource_id=str(new_session.id),
        ip_hash=ip_hash,
    )
    db.commit()
    return user, access_token, expires_in, new_raw_refresh


def logout_session(
    db: Session,
    *,
    raw_refresh_token: str | None,
    authenticated_user_id: uuid.UUID | None = None,
    ip_hash: str | None = None,
) -> None:
    """Revoke the presented refresh session idempotently and record an audit event."""
    now = datetime.now(timezone.utc)
    if not raw_refresh_token:
        if authenticated_user_id is not None:
            record_audit_event(
                db,
                event_type="logout",
                status="no_cookie_idempotent",
                user_id=authenticated_user_id,
                ip_hash=ip_hash,
            )
            db.commit()
        return

    token_hash = hash_token_sha256(raw_refresh_token)
    session_row = db.execute(
        select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
    ).scalar_one_or_none()

    if session_row is None:
        return

    if authenticated_user_id is not None and session_row.user_id != authenticated_user_id:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message="Session does not belong to the authenticated user.",
        )

    already_revoked = session_row.revoked_at is not None
    if not already_revoked:
        session_row.revoked_at = now
        record_audit_event(
            db,
            event_type="logout",
            status="success",
            user_id=session_row.user_id,
            resource_type="auth_session",
            resource_id=str(session_row.id),
            ip_hash=ip_hash,
        )
        db.commit()
    else:
        record_audit_event(
            db,
            event_type="logout",
            status="already_revoked_idempotent",
            user_id=session_row.user_id,
            resource_type="auth_session",
            resource_id=str(session_row.id),
            ip_hash=ip_hash,
        )
        db.commit()
