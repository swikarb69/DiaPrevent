"""Authentication, user profile, session, reset token, and consent ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Uuid,
    desc,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.db.models.assessment import Assessment, AssessmentResult
    from app.db.models.audit import AuditEvent
    from app.db.models.coach import CoachConversation

DIABETES_CARE_STATUSES: tuple[str, ...] = (
    "none",
    "unsure",
    "prediabetes",
    "diagnosed_type2",
    "diagnosed_type1",
    "diagnosed_gestational",
    "diagnosed_other",
)


class User(Base):
    """Primary user authentication identity (`users`)."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("uq_users_email_lower", func.lower(email), unique=True),
    )

    profile: Mapped[UserProfile | None] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,
    )
    auth_sessions: Mapped[list[AuthSession]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    password_reset_tokens: Mapped[list[PasswordResetToken]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    consents: Mapped[list[UserConsent]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    assessments: Mapped[list[Assessment]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    assessment_results: Mapped[list[AssessmentResult]] = relationship(
        back_populates="user",
        passive_deletes=True,
    )
    coach_conversations: Mapped[list[CoachConversation]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    audit_events: Mapped[list[AuditEvent]] = relationship(
        back_populates="user",
        passive_deletes=True,
    )


class AuthSession(Base):
    """Hashed refresh-token session lifecycle (`auth_sessions`)."""

    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_family_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    refresh_token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    user_agent_summary: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )

    __table_args__ = (
        Index("ix_auth_sessions_user_id_revoked_at", "user_id", "revoked_at"),
        Index("ix_auth_sessions_token_family_id", "token_family_id"),
    )

    user: Mapped[User] = relationship(back_populates="auth_sessions")


class PasswordResetToken(Base):
    """Single-use hashed password reset tokens (`password_reset_tokens`)."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )

    __table_args__ = (
        Index("ix_password_reset_tokens_user_id_used_at", "user_id", "used_at"),
    )

    user: Mapped[User] = relationship(back_populates="password_reset_tokens")


class UserProfile(Base):
    """User demographics and cohort eligibility gate (`user_profiles`)."""

    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    display_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_adult: Mapped[bool] = mapped_column(Boolean, nullable=False)
    diabetes_care_status: Mapped[str] = mapped_column(String(32), nullable=False)
    preferred_units: Mapped[str] = mapped_column(
        String(16), nullable=False, default="metric", server_default="metric"
    )
    age_bracket_default: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    sex_default: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "diabetes_care_status IN ('none', 'unsure', 'prediabetes', 'diagnosed_type2', 'diagnosed_type1', 'diagnosed_gestational', 'diagnosed_other')",
            name="diabetes_care_status_valid",
        ),
        CheckConstraint(
            "age_bracket_default IS NULL OR (age_bracket_default >= 1 AND age_bracket_default <= 13)",
            name="age_bracket_default_range",
        ),
        CheckConstraint(
            "sex_default IS NULL OR sex_default IN (0, 1)",
            name="sex_default_valid",
        ),
    )

    user: Mapped[User] = relationship(back_populates="profile")


class UserConsent(Base):
    """Immutable historical consent log (`user_consents`)."""

    __tablename__ = "user_consents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    consent_type: Mapped[str] = mapped_column(String(40), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )

    __table_args__ = (
        Index("ix_user_consents_user_type_recorded_at", "user_id", "consent_type", desc(recorded_at)),
    )

    user: Mapped[User] = relationship(back_populates="consents")
