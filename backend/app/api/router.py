"""Versioned API v1 router registration."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.privacy import router as privacy_router
from app.api.routes.profile import router as profile_router


def build_api_v1_router() -> APIRouter:
    """Construct the versioned `/api/v1` router."""
    api_router = APIRouter()
    api_router.include_router(health_router)
    api_router.include_router(auth_router)
    api_router.include_router(profile_router)
    api_router.include_router(privacy_router)
    return api_router
