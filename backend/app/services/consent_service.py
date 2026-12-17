"""Append-only user consent ledger queries and mutations."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models.auth import UserConsent
from app.schemas.auth import ConsentTypeLiteral
from app.schemas.privacy import ConsentRecordOut
from app.schemas.profile import ConsentSummaryOut
from app.services.audit_service import record_audit_event

ALL_CONSENT_TYPES: tuple[ConsentTypeLiteral, ...] = (
    "privacy_policy",
    "research_ml_disclaimer",
    "ai_coach_disclaimer",
)

REQUIRED_ML_CONSENTS: tuple[ConsentTypeLiteral, ...] = (
    "privacy_policy",
    "research_ml_disclaimer",
)

REQUIRED_COACH_CONSENTS: tuple[ConsentTypeLiteral, ...] = (
    "privacy_policy",
    "ai_coach_disclaimer",
)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def list_consent_history(db: Session, *, user_id: uuid.UUID) -> list[UserConsent]:
    """Return user consent records ordered newest-first."""
    stmt = (
        select(UserConsent)
        .where(UserConsent.user_id == user_id)
        .order_by(desc(UserConsent.recorded_at), desc(UserConsent.id))
    )
    return list(db.execute(stmt).scalars().all())


def get_latest_consents_map(
    db: Session,
    *,
    user_id: uuid.UUID,
) -> dict[ConsentTypeLiteral, UserConsent | None]:
    """Return the most recent consent record per consent category."""
    history = list_consent_history(db, user_id=user_id)
    latest: dict[ConsentTypeLiteral, UserConsent | None] = {
        consent_type: None for consent_type in ALL_CONSENT_TYPES
    }
    for row in history:
        ctype = row.consent_type
        if ctype in latest and latest[ctype] is None:  # type: ignore[index]
            latest[ctype] = row  # type: ignore[index]
    return latest


def build_consent_summary_map(
    latest_map: dict[ConsentTypeLiteral, UserConsent | None],
) -> dict[ConsentTypeLiteral, ConsentSummaryOut | None]:
    """Convert ORM latest-consent rows into API summary schemas."""
    out: dict[ConsentTypeLiteral, ConsentSummaryOut | None] = {}
    for ctype, row in latest_map.items():
        out[ctype] = (
            ConsentSummaryOut(
                consent_type=ctype,
                policy_version=row.policy_version,
                accepted=row.accepted,
                recorded_at=_as_utc(row.recorded_at),
            )
            if row is not None
            else None
        )
    return out


def build_consent_record_out(row: UserConsent) -> ConsentRecordOut:
    """Serialize a consent ORM row into its API representation."""
    return ConsentRecordOut(
        id=row.id,
        consent_type=row.consent_type,  # type: ignore[arg-type]
        policy_version=row.policy_version,
        accepted=row.accepted,
        recorded_at=_as_utc(row.recorded_at),
    )


def has_active_consent(
    latest_map: dict[ConsentTypeLiteral, UserConsent | None],
    consent_type: ConsentTypeLiteral,
) -> bool:
    """Return True strictly when the latest consent decision for the category is accepted."""
    row = latest_map.get(consent_type)
    return bool(row is not None and row.accepted is True)


def record_user_consent(
    db: Session,
    *,
    user_id: uuid.UUID,
    consent_type: ConsentTypeLiteral,
    policy_version: str,
    accepted: bool,
    ip_hash: str | None = None,
) -> UserConsent:
    """Append a versioned consent acceptance or revocation without overwriting history."""
    cleaned_version = policy_version.strip()
    now = datetime.now(timezone.utc)

    previous_latest = db.execute(
        select(UserConsent)
        .where(
            UserConsent.user_id == user_id,
            UserConsent.consent_type == consent_type,
        )
        .order_by(desc(UserConsent.recorded_at))
        .limit(1)
    ).scalar_one_or_none()
    if previous_latest is not None:
        prev_utc = _as_utc(previous_latest.recorded_at)
        if now <= prev_utc:
            now = prev_utc + timedelta(microseconds=1)

    consent_row = UserConsent(
        user_id=user_id,
        consent_type=consent_type,
        policy_version=cleaned_version,
        accepted=accepted,
        recorded_at=now,
    )
    db.add(consent_row)
    db.flush()

    record_audit_event(
        db,
        event_type="consent_recorded",
        status="success",
        user_id=user_id,
        resource_type="user_consent",
        resource_id=str(consent_row.id),
        ip_hash=ip_hash,
        metadata={
            "consent_type": consent_type,
            "policy_version": cleaned_version,
            "accepted": accepted,
        },
    )
    db.commit()
    db.refresh(consent_row)
    return consent_row
