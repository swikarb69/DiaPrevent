"""Pydantic v2 schemas for consent management, privacy data export, and account deletion."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.auth import CareStatusLiteral, ConsentTypeLiteral, PathwayLiteral


class ConsentRecordOut(BaseModel):
    """Single immutable entry in the user consent ledger."""

    id: uuid.UUID
    consent_type: ConsentTypeLiteral
    policy_version: str
    accepted: bool
    recorded_at: datetime


class ConsentListOut(BaseModel):
    """Latest effective consent decisions and complete chronological consent log."""

    latest: dict[ConsentTypeLiteral, ConsentRecordOut | None]
    history: list[ConsentRecordOut]


class ConsentCreateRequest(BaseModel):
    """Explicit consent grant or revocation payload."""

    model_config = ConfigDict(extra="forbid")

    consent_type: ConsentTypeLiteral
    policy_version: str = Field(min_length=1, max_length=32)
    accepted: bool


class AccountDeleteRequest(BaseModel):
    """Re-authentication payload required prior to irreversible account deletion."""

    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=1, max_length=256)


class ExportAccountOut(BaseModel):
    """Non-secret account identity fields included in user privacy export."""

    id: uuid.UUID
    email: EmailStr
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ExportProfileOut(BaseModel):
    """Profile metadata included in user privacy export."""

    display_name: str | None
    is_adult: bool
    diabetes_care_status: CareStatusLiteral
    pathway: PathwayLiteral
    preferred_units: str
    age_bracket_default: int | None
    sex_default: int | None
    created_at: datetime
    updated_at: datetime


class DataExportOut(BaseModel):
    """Complete JSON privacy export of user-owned records (zero secret hashes)."""

    exported_at: datetime
    export_notice: str
    account: ExportAccountOut
    profile: ExportProfileOut | None
    consents: list[ConsentRecordOut]
    assessments: list[dict[str, Any]]
    coach_conversations: list[dict[str, Any]]
