"""Single-use password reset token workflow and configurable email transports."""

from __future__ import annotations

import logging
import smtplib
import ssl
import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Literal, Protocol, cast
from urllib.parse import urlencode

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
    """Fail-safe disabled email sink used when SMTP credentials are not configured.

    Never logs or exposes plaintext reset tokens.
    """

    def __init__(self, *, reason: str = "smtp_not_configured") -> None:
        self.reason = reason

    def send_password_reset(self, message: DispatchedResetMessage) -> None:
        logger.info(
            "Password reset dispatch disabled (SMTP transport not active)",
            extra={"delivery_mode": self.reason},
        )


def _build_verified_ssl_context() -> ssl.SSLContext:
    """Create a strict TLS context, falling back to certifi CAs on Windows store errors."""
    try:
        return ssl.create_default_context()
    except ssl.SSLError:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())


class SmtpEmailTransport:
    """TLS-verified SMTP email transport (e.g., Gmail SMTP STARTTLS port 587)."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        from_email: str,
        use_tls: bool = True,
        timeout_seconds: float = 15.0,
        expire_minutes: int = 15,
        frontend_base_url: str | None = None,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._from_email = from_email
        self._use_tls = use_tls
        self._timeout_seconds = timeout_seconds
        self._expire_minutes = expire_minutes
        self._frontend_base_url = frontend_base_url.rstrip("/") if frontend_base_url else None

    def _build_message(self, message: DispatchedResetMessage) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = "DiaPrevent — Single-Use Password Reset Instructions"
        msg["From"] = self._from_email
        msg["To"] = message.recipient_email

        reset_link_block = ""
        if self._frontend_base_url:
            query = urlencode({"mode": "reset", "token": message.raw_token})
            reset_url = f"{self._frontend_base_url}/auth?{query}"
            reset_link_block = f"Reset link:\n{reset_url}\n\n"

        body = (
            "Hello,\n\n"
            "A password reset was requested for your DiaPrevent account.\n\n"
            f"{reset_link_block}"
            f"Single-use reset token:\n{message.raw_token}\n\n"
            f"This token expires in {self._expire_minutes} minutes and can only be used once.\n"
            "If you did not request a password reset, you can safely ignore this message.\n\n"
            "— DiaPrevent (Experimental Research & Educational Health Platform)\n"
        )
        msg.set_content(body)
        return msg

    def send_password_reset(self, message: DispatchedResetMessage) -> None:
        email_msg = self._build_message(message)
        ssl_context = _build_verified_ssl_context()
        try:
            if self._port == 465 and self._use_tls:
                with smtplib.SMTP_SSL(
                    self._host,
                    self._port,
                    timeout=self._timeout_seconds,
                    context=ssl_context,
                ) as smtp:
                    smtp.ehlo()
                    smtp.login(self._username, self._password)
                    smtp.send_message(email_msg)
            else:
                with smtplib.SMTP(self._host, self._port, timeout=self._timeout_seconds) as smtp:
                    smtp.ehlo()
                    if self._use_tls:
                        smtp.starttls(context=ssl_context)
                        smtp.ehlo()
                    smtp.login(self._username, self._password)
                    smtp.send_message(email_msg)
            logger.info(
                "Password reset email dispatched via SMTP",
                extra={"delivery_mode": "smtp", "smtp_host": self._host, "smtp_port": self._port},
            )
        except (smtplib.SMTPException, OSError, ssl.SSLError) as exc:
            logger.warning(
                "Password reset SMTP delivery failed",
                extra={"delivery_mode": "smtp", "reason": type(exc).__name__},
            )
            raise AppError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="EMAIL_DELIVERY_UNAVAILABLE",
                message="Password reset email service is temporarily unavailable. Please try again later.",
            ) from exc


def build_email_sink(settings: Settings) -> EmailTransport:
    """Select active email transport cleanly without exposing dev sink or missing secrets."""
    provider = settings.EMAIL_PROVIDER
    if provider == "disabled":
        return DeferredProductionEmailSink(reason="explicitly_disabled")

    if provider == "dev":
        if settings.APP_ENV in ("development", "test"):
            return DevEmailSink()
        return DeferredProductionEmailSink(reason="dev_disallowed_in_prod")

    smtp_password = settings.SMTP_PASSWORD.get_secret_value() if settings.SMTP_PASSWORD else ""
    smtp_ready = bool(
        settings.SMTP_HOST
        and settings.SMTP_USERNAME
        and smtp_password
        and settings.SMTP_FROM_EMAIL
        and (settings.SMTP_USE_TLS or settings.APP_ENV in ("development", "test"))
    )

    if provider == "smtp":
        if not smtp_ready:
            logger.warning(
                "EMAIL_PROVIDER='smtp' configured without complete SMTP credentials; failing safe to disabled",
                extra={"delivery_mode": "smtp_incomplete"},
            )
            return DeferredProductionEmailSink(reason="smtp_incomplete")
        return SmtpEmailTransport(
            host=settings.SMTP_HOST or "",
            port=settings.SMTP_PORT,
            username=settings.SMTP_USERNAME or "",
            password=smtp_password,
            from_email=settings.SMTP_FROM_EMAIL or "",
            use_tls=settings.SMTP_USE_TLS,
            timeout_seconds=settings.SMTP_TIMEOUT_SECONDS,
            expire_minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES,
            frontend_base_url=settings.FRONTEND_BASE_URL,
        )

    # provider == "auto"
    if settings.APP_ENV in ("development", "test"):
        return DevEmailSink()
    if smtp_ready:
        return SmtpEmailTransport(
            host=settings.SMTP_HOST or "",
            port=settings.SMTP_PORT,
            username=settings.SMTP_USERNAME or "",
            password=smtp_password,
            from_email=settings.SMTP_FROM_EMAIL or "",
            use_tls=settings.SMTP_USE_TLS,
            timeout_seconds=settings.SMTP_TIMEOUT_SECONDS,
            expire_minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES,
            frontend_base_url=settings.FRONTEND_BASE_URL,
        )
    return DeferredProductionEmailSink()


def get_email_transport_status(
    email_sink: EmailTransport | None,
) -> tuple[str, Literal["available", "not_configured"]]:
    """Return safe `(provider, readiness_state)` metadata without exposing credentials."""
    if isinstance(email_sink, SmtpEmailTransport):
        return ("smtp", "available")
    if isinstance(email_sink, DevEmailSink):
        return ("dev_sink", "available")
    return ("disabled", "not_configured")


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

    try:
        email_sink.send_password_reset(
            DispatchedResetMessage(
                recipient_email=user.email,
                raw_token=raw_token,
                expires_at=expires_at,
            )
        )
    except AppError:
        # Never leave an undelivered reset token active if SMTP transport failed.
        reset_row.used_at = datetime.now(timezone.utc)
        record_audit_event(
            db,
            event_type="password_reset_delivery_failed",
            status="error",
            user_id=user.id,
            resource_type="password_reset_token",
            resource_id=str(reset_row.id),
            ip_hash=ip_hash,
        )
        db.commit()
        raise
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
