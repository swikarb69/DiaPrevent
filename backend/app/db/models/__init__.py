"""Registry of the 10 approved Phase 5.2 Core MVP ORM models."""

from app.db.models.assessment import Assessment, AssessmentResult
from app.db.models.audit import AuditEvent
from app.db.models.auth import (
    DIABETES_CARE_STATUSES,
    AuthSession,
    PasswordResetToken,
    User,
    UserConsent,
    UserProfile,
)
from app.db.models.coach import CoachConversation, CoachMessage

MVP_TABLE_NAMES: tuple[str, ...] = (
    "users",
    "auth_sessions",
    "password_reset_tokens",
    "user_profiles",
    "user_consents",
    "assessments",
    "assessment_results",
    "coach_conversations",
    "coach_messages",
    "audit_events",
)

__all__ = [
    "Assessment",
    "AssessmentResult",
    "AuditEvent",
    "AuthSession",
    "CoachConversation",
    "CoachMessage",
    "DIABETES_CARE_STATUSES",
    "MVP_TABLE_NAMES",
    "PasswordResetToken",
    "User",
    "UserConsent",
    "UserProfile",
]
