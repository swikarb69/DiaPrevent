"""System health check routes for process liveness and initialization state."""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.core.config import Settings, get_settings
from app.schemas.health import IntegrationReadinessState, LivenessResponse, ReadinessResponse

router = APIRouter(prefix="/health", tags=["Health"])


def _resolve_settings(request: Request) -> Settings:
    app_settings = getattr(request.app.state, "settings", None)
    return app_settings if isinstance(app_settings, Settings) else get_settings()


@router.get(
    "/live",
    response_model=LivenessResponse,
    status_code=status.HTTP_200_OK,
    summary="Application process liveness probe",
)
async def get_liveness(request: Request) -> LivenessResponse:
    """Confirm the FastAPI process is running and serving HTTP requests."""
    settings = _resolve_settings(request)
    return LivenessResponse(
        status="alive",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Application initialization readiness probe (Phase 5.1)",
)
async def get_readiness(request: Request) -> ReadinessResponse:
    """Report application initialization without claiming unintegrated DB or ML readiness."""
    settings = _resolve_settings(request)
    return ReadinessResponse(
        status="initialized",
        app_initialized=bool(getattr(request.app.state, "initialized", True)),
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        integrations=IntegrationReadinessState(
            database="not_configured",
            ml_inference="not_configured",
        ),
    )
