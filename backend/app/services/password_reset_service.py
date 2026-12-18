"""Single-use password reset token workflow and development-only email sink."""

from __future__ import annotations

import logging
import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol, cast

from fastapi import status
from sqlalchemy import func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    PasswordPolicyError,
    generate_opaque_token,
    hash_password,
    hash_token_sha256,
    normalize_email,
    validate_password_policy,
)
from app.db.models.auth import PasswordResetToken, User
from app.services.audit_service import record_audit_event
from app.services.token_service import _as_utc, revoke_all_user_sessions

logger = logging.getLogger("diaprevent.password_reset")

GENERIC_RESET_REQUEST_MESSAGE = (
    "If an active account with that email exists, password reset instructions have been issued."
)


@dataclass(frozen=True)
class DispatchedResetMessage:
    """Structured password-reset email payload dispatched by a sink."""

    recipient_email: str
    raw_token: str
    expires_at: datetime


class EmailTransport(Protocol):
    """Transport abstraction separating dev email sink from deferred production SMTP."""

    def send_password_reset(self, message: DispatchedResetMessage) -> None: ...


class DevEmailSink:
    """Development/test-only email sink storing reset payloads in memory for local inspection.

    Never enabled in staging or production environments.
    """

    def __init__(self, *, max_messages: int = 100) -> None:
        self._messages: deque[DispatchedResetMessage] = deque(maxlen=max_messages)
        self._lock = threading.Lock()

    def send_password_reset(self, message: DispatchedResetMessage) -> None:
        with self._lock:
            self._messages.append(message)

    def list_messages(self) -> list[DispatchedResetMessage]:
        with self._lock:
            return list(self._messages)

    def latest_for_email(self, email: str) -> DispatchedResetMessage | None:
        target = normalize_email(email)
        with self._lock:
            for msg in reversed(self._messages):
                if msg.recipient_email == target:
                    return msg
        return None

    def clear(self) -> None:
        with self._lock:
            self._messages.clear()


class DeferredProductionEmailSink:
    """Staging/production sink placeholder until SMTP transport is integrated in Phase 5.x.

    Never logs or exposes plaintext reset tokens.
    """

    def send_password_reset(self, message: DispatchedResetMessage) -> None:
        logger.info(
            "Password reset dispatch deferred (production SMTP not integrated in Phase 5.3)",
            extra={"delivery_mode": "smtp_deferred"},
        )


def build_email_sink(settings: Settings) -> EmailTransport:
    """Select dev-only sink vs deferred production sink strictly by `APP_ENV`."""
    if settings.APP_ENV in ("development", "test"):
        return DevEmailSink()
    return DeferredProductionEmailSink()


def request_password_reset(
    db: Session,
    *,
    email: str,
    settings: Settings,
    email_sink: EmailTransport,
    ip_hash: str | None = None,
) -> str:
    """Generate a hashed single-use 256-bit reset token without revealing account existence."""
    normalized_email = normalize_email(email)
    user = db.execute(select(User).where(func.lower(User.email) == normalized_email)).scalar_one_or_none()

    if user is None or not user.is_active:
        record_audit_event(
            db,
            event_type="password_reset_requested",
            status="ignored",
            ip_hash=ip_hash,
        )
        db.commit()
        return GENERIC_RESET_REQUEST_MESSAGE

    now = datetime.now(timezone.utc)
    raw_token = generate_opaque_token(32)
    token_hash = hash_token_sha256(raw_token)
    expires_at = now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES)

    reset_row = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
        used_at=None,
    )
    db.add(reset_row)
    db.flush()

    record_audit_event(
        db,
        event_type="password_reset_requested",
        status="issued",
        user_id=user.id,
        resource_type="password_reset_token",
        resource_id=str(reset_row.id),
        ip_hash=ip_hash,
    )
    db.commit()

    email_sink.send_password_reset(
        DispatchedResetMessage(
            recipient_email=user.email,
            raw_token=raw_token,
            expires_at=expires_at,
        )
    )
    return GENERIC_RESET_REQUEST_MESSAGE


def confirm_password_reset(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
    ip_hash: str | None = None,
) -> str:
    """Validate token & policy, update Argon2id password, mark token used, and revoke sessions."""
    try:
        validated_pw = validate_password_policy(new_password)
    except PasswordPolicyError as exc:
        raise AppError(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="WEAK_PASSWORD",
            message=str(exc),
        ) from exc

    now = datetime.now(timezone.utc)
    token_hash = hash_token_sha256(raw_token)
    reset_row = db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    ).scalar_one_or_none()

    if reset_row is None or reset_row.used_at is not None or _as_utc(reset_row.expires_at) <= now:
        record_audit_event(
            db,
            event_type="password_reset_failed",
            status="invalid_or_expired_token",
            user_id=reset_row.user_id if reset_row is not None else None,
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_OR_EXPIRED_TOKEN",
            message="Password reset token is invalid or has expired.",
        )

    user = db.get(User, reset_row.user_id)
    if user is None or not user.is_active:
        record_audit_event(
            db,
            event_type="password_reset_failed",
            status="inactive_user",
            user_id=reset_row.user_id,
            ip_hash=ip_hash,
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_OR_EXPIRED_TOKEN",
            message="Password reset token is invalid or has expired.",
        )

    # Atomic single-use consumption prevents concurrent token reuse races.
    consume_stmt = (
        update(PasswordResetToken)
        .where(
            PasswordResetToken.id == reset_row.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )
    res = cast(CursorResult[Any], db.execute(consume_stmt))
    if int(res.rowcount or 0) != 1:
        db.rollback()
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_OR_EXPIRED_TOKEN",
            message="Password reset token is invalid or has expired.",
        )

    user.password_hash = hash_password(validated_pw)
    revoked_sessions = revoke_all_user_sessions(db, user_id=user.id, revoked_at=now)
    record_audit_event(
        db,
        event_type="password_reset_completed",
        status="success",
        user_id=user.id,
        resource_type="password_reset_token",
        resource_id=str(reset_row.id),
        ip_hash=ip_hash,
        metadata={"revoked_sessions": revoked_sessions},
    )
    db.commit()
    return "Password has been reset successfully. Existing sessions have been revoked."
