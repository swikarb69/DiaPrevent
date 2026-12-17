"""User profile management, JSON privacy export, and cascading account deletion."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import desc, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.core.security import verify_password
from app.db.models.assessment import Assessment
from app.db.models.audit import AuditEvent
from app.db.models.auth import User, UserProfile
from app.db.models.coach import CoachConversation
from app.schemas.privacy import (
    AccountDeleteRequest,
    DataExportOut,
    ExportAccountOut,
    ExportProfileOut,
)
from app.schemas.profile import ProfileOut, ProfileUpdateRequest
from app.services.audit_service import record_audit_event
from app.services.auth_service import resolve_user_pathway
from app.services.consent_service import (
    build_consent_record_out,
    build_consent_summary_map,
    get_latest_consents_map,
    has_active_consent,
    list_consent_history,
)
from app.services.eligibility_service import build_eligibility_out, evaluate_user_eligibility


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_profile_out(db: Session, *, user: User, profile: UserProfile) -> ProfileOut:
    """Assemble full profile, latest consents, onboarding indicator, and eligibility status."""
    latest_consents = get_latest_consents_map(db, user_id=user.id)
    decision = evaluate_user_eligibility(profile=profile, latest_consents=latest_consents)
    onboarding_complete = has_active_consent(latest_consents, "privacy_policy")

    return ProfileOut(
        user_id=user.id,
        email=user.email,
        display_name=profile.display_name,
        is_adult=profile.is_adult,
        diabetes_care_status=profile.diabetes_care_status,  # type: ignore[arg-type]
        pathway=decision.pathway,
        preferred_units=profile.preferred_units,  # type: ignore[arg-type]
        age_bracket_default=profile.age_bracket_default,
        sex_default=profile.sex_default,
        onboarding_complete=onboarding_complete,
        consents=build_consent_summary_map(latest_consents),
        eligibility=build_eligibility_out(decision),
        created_at=_as_utc(profile.created_at),
        updated_at=_as_utc(profile.updated_at),
    )


def update_user_profile(
    db: Session,
    *,
    user: User,
    profile: UserProfile,
    payload: ProfileUpdateRequest,
    ip_hash: str | None = None,
) -> ProfileOut:
    """Apply validated partial updates to the authenticated user's profile."""
    fields_set = payload.model_fields_set

    if "preferred_units" in fields_set and payload.preferred_units is None:
        raise AppError(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="VALIDATION_ERROR",
            message="preferred_units cannot be null when provided.",
        )
    if "diabetes_care_status" in fields_set and payload.diabetes_care_status is None:
        raise AppError(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="INVALID_CARE_STATUS",
            message="diabetes_care_status cannot be null when provided.",
        )

    changed_fields: list[str] = []
    if "display_name" in fields_set and profile.display_name != payload.display_name:
        profile.display_name = payload.display_name
        changed_fields.append("display_name")
    if "preferred_units" in fields_set and payload.preferred_units is not None:
        if profile.preferred_units != payload.preferred_units:
            profile.preferred_units = payload.preferred_units
            changed_fields.append("preferred_units")
    if "diabetes_care_status" in fields_set and payload.diabetes_care_status is not None:
        if profile.diabetes_care_status != payload.diabetes_care_status:
            profile.diabetes_care_status = payload.diabetes_care_status
            changed_fields.append("diabetes_care_status")
    if "age_bracket_default" in fields_set and profile.age_bracket_default != payload.age_bracket_default:
        profile.age_bracket_default = payload.age_bracket_default
        changed_fields.append("age_bracket_default")
    if "sex_default" in fields_set and profile.sex_default != payload.sex_default:
        profile.sex_default = payload.sex_default
        changed_fields.append("sex_default")

    if changed_fields:
        profile.updated_at = datetime.now(timezone.utc)
        pathway = resolve_user_pathway(
            is_adult=profile.is_adult,
            diabetes_care_status=profile.diabetes_care_status,
        )
        record_audit_event(
            db,
            event_type="profile_updated",
            status="success",
            user_id=user.id,
            resource_type="user_profile",
            resource_id=str(user.id),
            ip_hash=ip_hash,
            metadata={"changed_fields": changed_fields, "pathway": pathway},
        )
        db.commit()
        db.refresh(profile)

    return build_profile_out(db, user=user, profile=profile)


def export_user_data(
    db: Session,
    *,
    user: User,
    profile: UserProfile,
    ip_hash: str | None = None,
) -> DataExportOut:
    """Assemble a user's complete non-secret JSON privacy archive and log an audit event."""
    consents = list_consent_history(db, user_id=user.id)

    assessments = list(
        db.execute(
            select(Assessment)
            .where(Assessment.user_id == user.id)
            .options(selectinload(Assessment.results))
            .order_by(desc(Assessment.created_at))
        )
        .scalars()
        .all()
    )
    conversations = list(
        db.execute(
            select(CoachConversation)
            .where(CoachConversation.user_id == user.id)
            .options(selectinload(CoachConversation.messages))
            .order_by(desc(CoachConversation.updated_at))
        )
        .scalars()
        .all()
    )

    exported_assessments = [
        {
            "id": str(item.id),
            "experiment_id": item.experiment_id,
            "inputs": item.inputs_json,
            "height_cm": float(item.height_cm) if item.height_cm is not None else None,
            "weight_kg": float(item.weight_kg) if item.weight_kg is not None else None,
            "bmi_used": item.bmi_used,
            "age_bracket": item.age_bracket,
            "gen_hlth": item.gen_hlth,
            "created_at": _as_utc(item.created_at).isoformat(),
            "results": [
                {
                    "id": str(res.id),
                    "model_family": res.model_family,
                    "config_id": res.config_id,
                    "artifact_sha256": res.artifact_sha256,
                    "protocol_version": res.protocol_version,
                    "tau_screen": float(res.tau_screen),
                    "tau_f1": float(res.tau_f1),
                    "meets_screening_operating_point": res.meets_screening_operating_point,
                    "meets_f1_operating_point": res.meets_f1_operating_point,
                    "result_tier": res.result_tier,
                    "limitations_note": res.limitations_note,
                    "shap_base_value": res.shap_base_value,
                    "shap_output_scale": res.shap_output_scale,
                    "shap_contributions": res.shap_contributions_json,
                    "created_at": _as_utc(res.created_at).isoformat(),
                }
                for res in item.results
            ],
        }
        for item in assessments
    ]

    exported_conversations = [
        {
            "id": str(conv.id),
            "assessment_id": str(conv.assessment_id) if conv.assessment_id else None,
            "pathway_mode": conv.pathway_mode,
            "title": conv.title,
            "created_at": _as_utc(conv.created_at).isoformat(),
            "updated_at": _as_utc(conv.updated_at).isoformat(),
            "messages": [
                {
                    "id": str(msg.id),
                    "role": msg.role,
                    "content": msg.content,
                    "citations": msg.citations_json,
                    "emergency_triggered": msg.emergency_triggered,
                    "guardrail_flags": msg.guardrail_flags_json,
                    "created_at": _as_utc(msg.created_at).isoformat(),
                }
                for msg in sorted(conv.messages, key=lambda m: (_as_utc(m.created_at), str(m.id)))
            ],
        }
        for conv in conversations
    ]

    pathway = resolve_user_pathway(
        is_adult=profile.is_adult,
        diabetes_care_status=profile.diabetes_care_status,
    )

    record_audit_event(
        db,
        event_type="privacy_export_downloaded",
        status="success",
        user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
        ip_hash=ip_hash,
        metadata={
            "assessment_count": len(exported_assessments),
            "conversation_count": len(exported_conversations),
        },
    )
    db.commit()

    return DataExportOut(
        exported_at=datetime.now(timezone.utc),
        export_notice=(
            "DiaPrevent user privacy export. Password hashes, session token hashes, "
            "and system operational secrets are excluded."
        ),
        account=ExportAccountOut(
            id=user.id,
            email=user.email,
            is_active=user.is_active,
            created_at=_as_utc(user.created_at),
            updated_at=_as_utc(user.updated_at),
        ),
        profile=ExportProfileOut(
            display_name=profile.display_name,
            is_adult=profile.is_adult,
            diabetes_care_status=profile.diabetes_care_status,  # type: ignore[arg-type]
            pathway=pathway,
            preferred_units=profile.preferred_units,
            age_bracket_default=profile.age_bracket_default,
            sex_default=profile.sex_default,
            created_at=_as_utc(profile.created_at),
            updated_at=_as_utc(profile.updated_at),
        ),
        consents=[build_consent_record_out(row) for row in consents],
        assessments=exported_assessments,
        coach_conversations=exported_conversations,
    )


def delete_user_account(
    db: Session,
    *,
    user: User,
    payload: AccountDeleteRequest,
    ip_hash: str | None = None,
) -> None:
    """Re-authenticate password, hard-delete user data, and retain anonymized audit trail."""
    if not verify_password(payload.password, user.password_hash):
        record_audit_event(
            db,
            event_type="account_deletion_failed",
            status="failure",
            user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            ip_hash=ip_hash,
            metadata={"reason": "invalid_password"},
        )
        db.commit()
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_PASSWORD",
            message="Password confirmation is incorrect.",
        )

    user_id_str = str(user.id)

    # Anonymize historical audit trail rows explicitly prior to deleting the user record.
    db.execute(
        update(AuditEvent)
        .where(AuditEvent.user_id == user.id)
        .values(user_id=None)
    )
    record_audit_event(
        db,
        event_type="account_deleted",
        status="success",
        user_id=None,
        resource_type="user",
        resource_id=user_id_str,
        ip_hash=ip_hash,
        metadata={"deleted_by": "self_service"},
    )
    db.delete(user)
    db.commit()
