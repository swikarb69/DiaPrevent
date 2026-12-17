"""System health check routes for process liveness and database readiness."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.db.session import DatabaseManager
from app.schemas.health import IntegrationReadinessState, LivenessResponse, ReadinessResponse

router = APIRouter(prefix="/health", tags=["Health"])
logger = logging.getLogger("diaprevent.health")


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
    """Confirm the FastAPI process is running independently of DB availability."""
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
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
    summary="Application initialization and database readiness probe",
)
async def get_readiness(request: Request) -> JSONResponse:
    """Report application initialization and real database connectivity status."""
    settings = _resolve_settings(request)
    db_manager = getattr(request.app.state, "db", None)

    if not isinstance(db_manager, DatabaseManager):
        payload = ReadinessResponse(
            status="initialized",
            app_initialized=bool(getattr(request.app.state, "initialized", True)),
            service=settings.APP_NAME,
            version=settings.APP_VERSION,
            integrations=IntegrationReadinessState(
                database="not_configured",
                ml_inference="not_configured",
            ),
        )
        return JSONResponse(status_code=status.HTTP_200_OK, content=payload.model_dump())

    if db_manager.check_connectivity():
        payload = ReadinessResponse(
            status="initialized",
            app_initialized=bool(getattr(request.app.state, "initialized", True)),
            service=settings.APP_NAME,
            version=settings.APP_VERSION,
            integrations=IntegrationReadinessState(
                database="available",
                ml_inference="not_configured",
            ),
        )
        return JSONResponse(status_code=status.HTTP_200_OK, content=payload.model_dump())

    logger.warning(
        "Database readiness check failed",
        extra={"database_backend": db_manager.backend_name},
    )
    payload = ReadinessResponse(
        status="unavailable",
        app_initialized=bool(getattr(request.app.state, "initialized", True)),
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        integrations=IntegrationReadinessState(
            database="unavailable",
            ml_inference="not_configured",
        ),
    )
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=payload.model_dump())
