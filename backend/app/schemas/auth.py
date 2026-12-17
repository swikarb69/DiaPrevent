"""Pydantic v2 request and response schemas for authentication endpoints."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CareStatusLiteral = Literal[
    "none",
    "unsure",
    "prediabetes",
    "diagnosed_type2",
    "diagnosed_type1",
    "diagnosed_gestational",
    "diagnosed_other",
]

ConsentTypeLiteral = Literal[
    "privacy_policy",
    "research_ml_disclaimer",
    "ai_coach_disclaimer",
]

PathwayLiteral = Literal[
    "adult_assessment",
    "status_clarification_educational",
    "prediabetes_support",
    "diagnosed_support",
    "pediatric_blocked",
]


class ConsentInput(BaseModel):
    """Explicit consent decision submitted by a user."""

    model_config = ConfigDict(extra="forbid")

    consent_type: ConsentTypeLiteral
    policy_version: str = Field(min_length=1, max_length=32)
    accepted: bool


class RegisterRequest(BaseModel):
    """User registration payload matching `docs/architecture/api_design.md`."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    display_name: str | None = Field(default=None, max_length=100)
    is_adult_attested: bool
    diabetes_care_status: CareStatusLiteral
    consents: list[ConsentInput] = Field(default_factory=list)


class LoginRequest(BaseModel):
    """User login payload."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class UserSummaryOut(BaseModel):
    """Safe public user summary returned on authentication responses (never password hashes)."""

    model_config = ConfigDict(from_attributes=False)

    id: uuid.UUID
    email: EmailStr
    is_adult: bool
    diabetes_care_status: CareStatusLiteral
    pathway: PathwayLiteral


class AuthResponse(BaseModel):
    """Authentication response returning safe user summary and short-lived Bearer JWT."""

    user: UserSummaryOut
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in_sec: int


class PasswordResetRequest(BaseModel):
    """Request a single-use password reset token."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class PasswordResetRequestResponse(BaseModel):
    """Generic account-enumeration-safe response for password reset requests."""

    message: str


class PasswordResetConfirmRequest(BaseModel):
    """Complete password reset using an opaque reset token and new password."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class PasswordResetConfirmResponse(BaseModel):
    """Confirmation message after password reset completion."""

    message: str
