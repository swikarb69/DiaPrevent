"""Health probe response schemas for Phase 5.2 backend foundation."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class LivenessResponse(BaseModel):
    """Process liveness response returned by `/health/live`."""

    status: Literal["alive"]
    service: str
    version: str
    environment: str


class IntegrationReadinessState(BaseModel):
    """Explicit readiness state of backend dependencies."""

    database: Literal["not_configured", "available", "unavailable"]
    ml_inference: Literal["not_configured", "available", "unavailable"]


class ReadinessResponse(BaseModel):
    """Initialization and dependency readiness response returned by `/health/ready`."""

    status: Literal["initialized", "unavailable"]
    app_initialized: bool
    service: str
    version: str
    integrations: IntegrationReadinessState


class OptionalServiceReadiness(BaseModel):
    """Safe non-secret status of an optional external service integration."""

    provider: str
    status: Literal["available", "not_configured"]


class IntegrationsStatusResponse(BaseModel):
    """Complete non-secret integration status summary returned by `/health/integrations`."""

    database: Literal["not_configured", "available", "unavailable"]
    ml_inference: Literal["not_configured", "available", "unavailable"]
    llm_coach: OptionalServiceReadiness
    email_delivery: OptionalServiceReadiness
