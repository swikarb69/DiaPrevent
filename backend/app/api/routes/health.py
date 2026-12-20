"""System health check routes for process liveness and database readiness."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.db.session import DatabaseManager
from app.schemas.health import (
    IntegrationReadinessState,
    IntegrationsStatusResponse,
    LivenessResponse,
    OptionalServiceReadiness,
    ReadinessResponse,
)
from app.services.llm_client import get_llm_client_status
from app.services.password_reset_service import get_email_transport_status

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
    summary="Application initialization, database, and ML bundle readiness probe",
)
async def get_readiness(request: Request) -> JSONResponse:
    """Report application initialization, database connectivity, and verified ML bundle readiness."""
    settings = _resolve_settings(request)
    db_manager = getattr(request.app.state, "db", None)
    ml_service = getattr(request.app.state, "ml_service", None)

    if not isinstance(db_manager, DatabaseManager):
        db_state = "not_configured"
    elif db_manager.check_connectivity():
        db_state = "available"
    else:
        logger.warning(
            "Database readiness check failed",
            extra={"database_backend": db_manager.backend_name},
        )
        db_state = "unavailable"

    ml_state = ml_service.readiness_state if ml_service is not None else "not_configured"
    is_available = db_state != "unavailable" and ml_state != "unavailable"

    payload = ReadinessResponse(
        status="initialized" if is_available else "unavailable",
        app_initialized=bool(getattr(request.app.state, "initialized", True)),
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        integrations=IntegrationReadinessState(
            database=db_state,
            ml_inference=ml_state,
        ),
    )
    return JSONResponse(
        status_code=status.HTTP_200_OK if is_available else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload.model_dump(),
    )


@router.get(
    "/integrations",
    response_model=IntegrationsStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect non-secret configuration status for database, ML bundle, LLM, and email",
)
async def get_integrations_status(request: Request) -> IntegrationsStatusResponse:
    """Report non-secret provider readiness without issuing unnecessary external calls."""
    db_manager = getattr(request.app.state, "db", None)
    ml_service = getattr(request.app.state, "ml_service", None)
    llm_client = getattr(request.app.state, "llm_client", None)
    email_sink = getattr(request.app.state, "email_sink", None)

    if not isinstance(db_manager, DatabaseManager):
        db_state = "not_configured"
    elif db_manager.check_connectivity():
        db_state = "available"
    else:
        db_state = "unavailable"

    ml_state = ml_service.readiness_state if ml_service is not None else "not_configured"
    llm_provider, llm_state = get_llm_client_status(llm_client)
    email_provider, email_state = get_email_transport_status(email_sink)

    return IntegrationsStatusResponse(
        database=db_state,
        ml_inference=ml_state,
        llm_coach=OptionalServiceReadiness(provider=llm_provider, status=llm_state),
        email_delivery=OptionalServiceReadiness(provider=email_provider, status=email_state),
    )
