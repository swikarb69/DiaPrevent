"""Pydantic v2 schemas for user profiles, pathway status, and eligibility endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.auth import CareStatusLiteral, ConsentTypeLiteral, PathwayLiteral

PreferredUnitsLiteral = Literal["metric", "imperial"]


class ConsentSummaryOut(BaseModel):
    """Latest effective consent status for a single consent category."""

    consent_type: ConsentTypeLiteral
    policy_version: str
    accepted: bool
    recorded_at: datetime


class EligibilityStatusOut(BaseModel):
    """Server-computed research ML & AI Coach cohort eligibility status."""

    pathway: PathwayLiteral
    eligible_for_research_ml: bool
    eligible_for_ai_coach: bool
    block_reason_code: str | None = None
    block_message: str | None = None
    missing_consents: list[ConsentTypeLiteral] = Field(default_factory=list)
    pathway_guidance: str


class ProfileOut(BaseModel):
    """Authenticated user's profile, resolved pathway, latest consents, and eligibility."""

    user_id: uuid.UUID
    email: EmailStr
    display_name: str | None
    is_adult: bool
    diabetes_care_status: CareStatusLiteral
    pathway: PathwayLiteral
    preferred_units: PreferredUnitsLiteral
    age_bracket_default: int | None
    sex_default: int | None
    onboarding_complete: bool
    consents: dict[ConsentTypeLiteral, ConsentSummaryOut | None]
    eligibility: EligibilityStatusOut
    created_at: datetime
    updated_at: datetime


class ProfileUpdateRequest(BaseModel):
    """Partial update payload for user preferences, care status, and survey defaults."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=100)
    preferred_units: PreferredUnitsLiteral | None = None
    diabetes_care_status: CareStatusLiteral | None = None
    age_bracket_default: int | None = Field(default=None, ge=1, le=13)
    sex_default: int | None = Field(default=None, ge=0, le=1)

    @field_validator("display_name", mode="before")
    @classmethod
    def _clean_display_name(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("display_name must be a string.")
        cleaned = value.strip()
        return cleaned if cleaned else None
