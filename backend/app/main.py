"""FastAPI application factory and ASGI entrypoint for DiaPrevent (Phase 5.1)."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.router import build_api_v1_router
from app.api.routes.health import router as health_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_request_id, reset_request_id, set_request_id
from app.core.rate_limit import InMemoryRateLimiter
from app.db.session import DatabaseManager
from app.schemas.errors import ErrorDetail, ErrorResponse
from app.services.llm_client import build_llm_client
from app.services.ml_service import MLInferenceService
from app.services.password_reset_service import build_email_sink


class _PayloadTooLargeError(Exception):
    """Internal signal raised when streamed HTTP request body exceeds MAX_REQUEST_BODY_BYTES."""


class MaxRequestBodySizeMiddleware:
    """Reject oversized HTTP request payloads early before full JSON deserialization."""

    def __init__(self, app: ASGIApp, *, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = scope.get("headers", ())
        for raw_name, raw_value in headers:
            if raw_name.lower() == b"content-length":
                try:
                    content_length = int(raw_value.decode("ascii"))
                except (UnicodeDecodeError, ValueError):
                    await self._send_error(
                        scope,
                        receive,
                        send,
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="INVALID_CONTENT_LENGTH",
                        message="Malformed Content-Length header.",
                    )
                    return
                if content_length > self.max_bytes:
                    await self._send_error(
                        scope,
                        receive,
                        send,
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE
                        if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
                        else 413,
                        code="PAYLOAD_TOO_LARGE",
                        message=f"Request payload exceeds {self.max_bytes} byte limit.",
                    )
                    return

        received_bytes = 0
        response_started = False

        async def _limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message.get("type") == "http.request":
                chunk = message.get("body", b"")
                received_bytes += len(chunk)
                if received_bytes > self.max_bytes:
                    raise _PayloadTooLargeError()
            return message

        async def _tracked_send(message: Message) -> None:
            nonlocal response_started
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, _limited_receive, _tracked_send)
        except _PayloadTooLargeError:
            if not response_started:
                await self._send_error(
                    scope,
                    receive,
                    send,
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE
                    if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
                    else 413,
                    code="PAYLOAD_TOO_LARGE",
                    message=f"Request payload exceeds {self.max_bytes} byte limit.",
                )

    @staticmethod
    async def _send_error(
        scope: Scope,
        receive: Receive,
        send: Send,
        *,
        status_code: int,
        code: str,
        message: str,
    ) -> None:
        state = scope.get("state")
        if isinstance(state, dict):
            req_id = state.get("request_id")
        else:
            req_id = getattr(state, "request_id", None) if state is not None else None
        envelope = ErrorResponse(
            error=ErrorDetail(
                code=code,
                message=message,
                details=None,
                request_id=req_id or get_request_id(),
            )
        )
        response = JSONResponse(status_code=status_code, content=envelope.model_dump())
        await response(scope, receive, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    resolved_settings = settings if settings is not None else get_settings()
    app_logger = configure_logging(resolved_settings.LOG_LEVEL)
    db_manager = DatabaseManager(resolved_settings) if resolved_settings.DATABASE_URL else None
    ml_service = MLInferenceService.from_settings(resolved_settings)
    llm_client = build_llm_client(resolved_settings)

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI) -> AsyncIterator[None]:
        fastapi_app.state.initialized = True
        app_logger.info(
            "DiaPrevent backend initialized",
            extra={
                "app_name": resolved_settings.APP_NAME,
                "app_env": resolved_settings.APP_ENV,
                "app_version": resolved_settings.APP_VERSION,
                "api_v1_prefix": resolved_settings.API_V1_PREFIX,
                "log_level": resolved_settings.LOG_LEVEL,
                "cors_origin_count": len(resolved_settings.CORS_ALLOWED_ORIGINS),
                "database_configured": db_manager is not None,
                "database_backend": db_manager.backend_name if db_manager is not None else None,
                "ml_inference_state": ml_service.readiness_state,
                "llm_provider": llm_client.provider_name,
            },
        )
        yield
        fastapi_app.state.initialized = False
        if db_manager is not None:
            db_manager.dispose()
        app_logger.info("DiaPrevent backend shutting down")

    application = FastAPI(
        title=resolved_settings.APP_NAME,
        version=resolved_settings.APP_VERSION,
        debug=resolved_settings.DEBUG,
        lifespan=lifespan,
        docs_url="/docs" if resolved_settings.APP_ENV != "production" else None,
        redoc_url="/redoc" if resolved_settings.APP_ENV != "production" else None,
        openapi_url="/openapi.json" if resolved_settings.APP_ENV != "production" else None,
    )
    application.state.settings = resolved_settings
    application.state.db = db_manager
    application.state.ml_service = ml_service
    application.state.llm_client = llm_client
    application.state.rate_limiter = InMemoryRateLimiter()
    application.state.email_sink = build_email_sink(resolved_settings)
    application.state.initialized = True

    application.add_middleware(
        MaxRequestBodySizeMiddleware,
        max_bytes=resolved_settings.MAX_REQUEST_BODY_BYTES,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.CORS_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @application.middleware("http")
    async def _request_context_middleware(request: Request, call_next) -> Response:
        incoming_id = request.headers.get("X-Request-ID", "").strip()
        req_id = (
            incoming_id[:64]
            if incoming_id and incoming_id.replace("-", "").replace("_", "").isalnum()
            else f"req_{uuid.uuid4().hex[:12]}"
        )
        request.state.request_id = req_id
        token = set_request_id(req_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            reset_request_id(token)

        response.headers["X-Request-ID"] = req_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if resolved_settings.APP_ENV in ("staging", "production"):
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        if request.url.path.startswith(resolved_settings.API_V1_PREFIX) or request.url.path.startswith(
            "/health"
        ):
            response.headers.setdefault("Cache-Control", "no-store")
            response.headers.setdefault("Pragma", "no-cache")
            response.headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
        logging.getLogger("diaprevent.http").info(
            "HTTP request processed",
            extra={
                "request_id": req_id,
                "method": request.method,
                "route": request.url.path,
                "status_code": response.status_code,
                "latency_ms": elapsed_ms,
            },
        )
        return response

    register_exception_handlers(application)

    # Root health probes (`/health/live`, `/health/ready`) and versioned `/api/v1` mount
    application.include_router(health_router)
    application.include_router(build_api_v1_router(), prefix=resolved_settings.API_V1_PREFIX)

    return application


app = create_app()
