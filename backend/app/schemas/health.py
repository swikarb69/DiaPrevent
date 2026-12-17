"""Health probe response schemas for Phase 5.1 foundation."""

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

    database: Literal["not_configured"]
    ml_inference: Literal["not_configured"]


class ReadinessResponse(BaseModel):
    """Initialization readiness response returned by `/health/ready`."""

    status: Literal["initialized"]
    app_initialized: bool
    service: str
    version: str
    integrations: IntegrationReadinessState
