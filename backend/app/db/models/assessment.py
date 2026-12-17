"""Assessment survey input snapshot and model result ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CHAR,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONVariant, utc_now

if TYPE_CHECKING:
    from app.db.models.auth import User
    from app.db.models.coach import CoachConversation


class Assessment(Base):
    """Immutable snapshot of submitted 21-item BRFSS research inputs (`assessments`)."""

    __tablename__ = "assessments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    experiment_id: Mapped[str] = mapped_column(
        String(16), nullable=False, default="C", server_default="C"
    )
    inputs_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, nullable=False)
    height_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    bmi_used: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    age_bracket: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    gen_hlth: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("bmi_used >= 10 AND bmi_used <= 100", name="bmi_used_range"),
        CheckConstraint("age_bracket >= 1 AND age_bracket <= 13", name="age_bracket_range"),
        CheckConstraint("gen_hlth >= 1 AND gen_hlth <= 5", name="gen_hlth_range"),
        Index("ix_assessments_user_id_created_at", "user_id", desc(created_at)),
    )

    user: Mapped[User] = relationship(back_populates="assessments")
    results: Mapped[list[AssessmentResult]] = relationship(
        back_populates="assessment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    coach_conversations: Mapped[list[CoachConversation]] = relationship(
        back_populates="assessment",
        passive_deletes=True,
    )


class AssessmentResult(Base):
    """Immutable ML evaluation output and local SHAP record (`assessment_results`)."""

    __tablename__ = "assessment_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    model_family: Mapped[str] = mapped_column(String(32), nullable=False)
    config_id: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    protocol_version: Mapped[str] = mapped_column(String(32), nullable=False)
    predicted_probability: Mapped[float] = mapped_column(Double, nullable=False)
    tau_screen: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    tau_f1: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    meets_screening_operating_point: Mapped[bool] = mapped_column(Boolean, nullable=False)
    meets_f1_operating_point: Mapped[bool] = mapped_column(Boolean, nullable=False)
    result_tier: Mapped[str] = mapped_column(String(40), nullable=False)
    limitations_note: Mapped[str] = mapped_column(Text, nullable=False)
    shap_base_value: Mapped[float | None] = mapped_column(Double, nullable=True)
    shap_output_scale: Mapped[str | None] = mapped_column(String(32), nullable=True)
    shap_contributions_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSONVariant, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "assessment_id",
            "model_family",
            "config_id",
            name="uq_assessment_results_assessment_model_config",
        ),
        CheckConstraint(
            "predicted_probability >= 0.0 AND predicted_probability <= 1.0",
            name="predicted_probability_range",
        ),
        CheckConstraint(
            "result_tier IN ('below_research_operating_points', 'research_screening_band', 'research_balanced_band')",
            name="result_tier_valid",
        ),
        Index("ix_assessment_results_user_id_created_at", "user_id", desc(created_at)),
    )

    assessment: Mapped[Assessment] = relationship(back_populates="results")
    user: Mapped[User] = relationship(back_populates="assessment_results")
