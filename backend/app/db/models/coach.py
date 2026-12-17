"""AI Health Coach conversation and message ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    asc,
    desc,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONVariant, utc_now

if TYPE_CHECKING:
    from app.db.models.assessment import Assessment
    from app.db.models.auth import User


class CoachConversation(Base):
    """AI Health Coach conversation thread root (`coach_conversations`)."""

    __tablename__ = "coach_conversations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    assessment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("assessments.id", ondelete="SET NULL"), nullable=True
    )
    pathway_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str | None] = mapped_column(String(140), nullable=True)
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
        Index("ix_coach_conversations_user_id_updated_at", "user_id", desc(updated_at)),
    )

    user: Mapped[User] = relationship(back_populates="coach_conversations")
    assessment: Mapped[Assessment | None] = relationship(back_populates="coach_conversations")
    messages: Mapped[list[CoachMessage]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="CoachMessage.created_at.asc()",
    )


class CoachMessage(Base):
    """Ordered user/assistant/guardrail turn log (`coach_messages`)."""

    __tablename__ = "coach_messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("coach_conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations_json: Mapped[list[dict[str, Any]] | dict[str, Any] | None] = mapped_column(
        JSONVariant, nullable=True
    )
    emergency_triggered: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    guardrail_flags_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSONVariant, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'assistant', 'system_notice')",
            name="role_valid",
        ),
        Index("ix_coach_messages_conversation_id_created_at", "conversation_id", asc(created_at)),
    )

    conversation: Mapped[CoachConversation] = relationship(back_populates="messages")
