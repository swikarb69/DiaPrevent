"""Structured JSON application logging with PII/secret redaction."""

from __future__ import annotations

import contextvars
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

_request_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)

SENSITIVE_KEY_MARKERS = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "credential",
    "smtp_username",
    "database_url",
    "db_url",
    "dsn",
    "connection_string",
    "email",
    "inputs_json",
    "health_measurements",
    "coach_messages",
)

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE)
_KV_SECRET_RE = re.compile(
    r"((?:password|secret|token|api_key|authorization|cookie|database_url)\s*[=:]\s*)([^\s,;]+)",
    re.IGNORECASE,
)
_URL_CREDENTIAL_RE = re.compile(r"([a-zA-Z0-9+.\-]+://[^:/@\s]+:)([^@\s]+)(@)")


def set_request_id(request_id: str | None) -> contextvars.Token[str | None]:
    """Bind the active request identifier to the current async execution context."""
    return _request_id_ctx.set(request_id)


def reset_request_id(token: contextvars.Token[str | None]) -> None:
    """Restore the prior request identifier context token."""
    _request_id_ctx.reset(token)


def get_request_id() -> str | None:
    """Return the active request identifier, if inside a request context."""
    return _request_id_ctx.get()


def redact_sensitive_text(text: str) -> str:
    """Scrub common credential, URL password, or token patterns from free-form log strings."""
    masked = _BEARER_RE.sub(r"\1[REDACTED]", text)
    masked = _URL_CREDENTIAL_RE.sub(r"\1[REDACTED]\3", masked)
    return _KV_SECRET_RE.sub(r"\1[REDACTED]", masked)


def sanitize_log_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """Redact values whose keys indicate credentials, tokens, or private health/user payloads."""
    sanitized: dict[str, Any] = {}
    for key, val in data.items():
        lower_key = key.lower()
        if any(marker in lower_key for marker in SENSITIVE_KEY_MARKERS):
            sanitized[key] = "[REDACTED]"
        elif isinstance(val, dict):
            sanitized[key] = sanitize_log_mapping(val)
        elif isinstance(val, str):
            sanitized[key] = redact_sensitive_text(val)
        else:
            sanitized[key] = val
    return sanitized


class StructuredJsonFormatter(logging.Formatter):
    """Emit single-line JSON log records with UTC timestamps and request correlation."""

    _RESERVED_ATTRS = frozenset(
        {
            "args",
            "asctime",
            "created",
            "exc_info",
            "exc_text",
            "filename",
            "funcName",
            "levelname",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "message",
            "msg",
            "name",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "thread",
            "threadName",
            "taskName",
        }
    )

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
        }
        req_id = getattr(record, "request_id", None) or get_request_id()
        if req_id is not None:
            payload["request_id"] = req_id

        extra_fields: dict[str, Any] = {}
        for key, value in record.__dict__.items():
            if key not in self._RESERVED_ATTRS and not key.startswith("_"):
                extra_fields[key] = value
        if extra_fields:
            payload.update(sanitize_log_mapping(extra_fields))

        if record.exc_info:
            payload["exception_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"

        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure the `diaprevent` application logger hierarchy without duplicating handlers."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    app_logger = logging.getLogger("diaprevent")
    app_logger.setLevel(numeric_level)
    app_logger.propagate = False

    if not any(
        isinstance(getattr(h, "formatter", None), StructuredJsonFormatter) for h in app_logger.handlers
    ):
        app_logger.handlers.clear()
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        app_logger.addHandler(handler)

    for existing_handler in app_logger.handlers:
        existing_handler.setLevel(numeric_level)

    return app_logger
