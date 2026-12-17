"""Pydantic v2 request and response schemas for the AI Health Coach endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import PathwayLiteral


class CitationOut(BaseModel):
    """Curated educational source citation returned alongside coach responses."""

    source_id: str
    title: str
    url: str


class CoachConversationCreateRequest(BaseModel):
    """Create a new AI Health Coach thread optionally grounded in an owned assessment."""

    model_config = ConfigDict(extra="forbid")

    assessment_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=140)


class CoachConversationOut(BaseModel):
    """Summary metadata for a user-owned AI Health Coach conversation."""

    id: uuid.UUID
    assessment_id: uuid.UUID | None
    pathway_mode: PathwayLiteral
    title: str | None
    created_at: datetime
    updated_at: datetime


class CoachConversationListResponse(BaseModel):
    """List of authenticated user's coach conversations ordered newest-first."""

    items: list[CoachConversationOut]
    total: int


class CoachMessageCreateRequest(BaseModel):
    """User prompt submitted to the AI Health Coach (validated non-empty and bounded)."""

    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=2000)


class CoachMessageOut(BaseModel):
    """Single conversation turn including citations and medical safety metadata."""

    id: uuid.UUID
    role: Literal["user", "assistant", "system_notice"]
    content: str
    citations: list[CitationOut] = Field(default_factory=list)
    emergency_triggered: bool = False
    guardrail_flags: dict[str, Any] | None = None
    disclaimer: str
    created_at: datetime


class CoachMessageListResponse(BaseModel):
    """Ordered conversation history returned for `GET /coach/conversations/{conv_id}/messages`."""

    conversation: CoachConversationOut
    messages: list[CoachMessageOut]


class CoachMessageSendResponse(BaseModel):
    """Response wrapper matching `docs/architecture/api_design.md` Section 5."""

    user_message: CoachMessageOut
    message: CoachMessageOut
