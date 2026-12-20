"""Tests for centralized backend settings validation and structured logging redaction."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from app.core.config import Settings, get_settings, mask_database_url
from app.core.logging import StructuredJsonFormatter, reset_request_id, sanitize_log_mapping, set_request_id
from pydantic import ValidationError


def test_settings_safe_defaults() -> None:
    """Default configuration uses safe non-debug values and expected prefixes."""
    cfg = Settings(_env_file=None)
    assert cfg.APP_NAME == "DiaPrevent API"
    assert cfg.APP_ENV == "development"
    assert cfg.APP_VERSION == "0.1.0"
    assert cfg.API_V1_PREFIX == "/api/v1"
    assert cfg.DEBUG is False
    assert cfg.HOST == "127.0.0.1"
    assert cfg.PORT == 8000
    assert cfg.LOG_LEVEL == "INFO"
    assert cfg.CORS_ALLOWED_ORIGINS == ["http://localhost:5173", "http://127.0.0.1:5173"]
    assert cfg.DATABASE_URL is None
    assert cfg.DB_POOL_SIZE == 5
    assert cfg.DB_MAX_OVERFLOW == 10
    assert cfg.DB_POOL_TIMEOUT == 30
    assert cfg.DB_ECHO is False


def test_settings_loads_isolated_env_and_comma_cors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Environment overrides and `.env` files load cleanly without modifying source files."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "APP_NAME=DiaPrevent Test",
                "APP_ENV=staging",
                "APP_VERSION=0.2.0",
                "API_V1_PREFIX=/api/v2/",
                "PORT=9001",
                "LOG_LEVEL=debug",
                "JWT_SECRET_KEY=" + ("S" * 40),
                "CORS_ALLOWED_ORIGINS=https://app.example.edu, http://localhost:3000/",
            ]
        ),
        encoding="utf-8",
    )

    get_settings.cache_clear()
    try:
        cfg = Settings(_env_file=env_file)
        assert cfg.APP_NAME == "DiaPrevent Test"
        assert cfg.APP_ENV == "staging"
        assert cfg.APP_VERSION == "0.2.0"
        assert cfg.API_V1_PREFIX == "/api/v2"
        assert cfg.PORT == 9001
        assert cfg.LOG_LEVEL == "DEBUG"
        assert cfg.CORS_ALLOWED_ORIGINS == ["https://app.example.edu", "http://localhost:3000"]

        monkeypatch.setenv("PORT", "8088")
        monkeypatch.setenv("LOG_LEVEL", "warning")
        cached = get_settings()
        assert cached.PORT == 8088
        assert cached.LOG_LEVEL == "WARNING"
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"APP_ENV": "invalid_env"},
        {"LOG_LEVEL": "VERBOSE"},
        {"PORT": 0},
        {"PORT": 70000},
        {"API_V1_PREFIX": "api/v1"},
        {"API_V1_PREFIX": "/"},
        {"APP_NAME": "   "},
        {"CORS_ALLOWED_ORIGINS": ["ftp://invalid.example.com"]},
        {"APP_ENV": "production", "DEBUG": True},
        {"APP_ENV": "production", "CORS_ALLOWED_ORIGINS": ["*"]},
        {"APP_ENV": "production", "DB_ECHO": True},
        {"APP_ENV": "production", "DATABASE_URL": "sqlite:///./prod.db"},
        {"DATABASE_URL": "mysql+pymysql://user:pass@localhost/db"},
        {"DATABASE_URL": "not-a-valid-db-url"},
        {"DB_POOL_SIZE": 0},
        {"DB_POOL_TIMEOUT": 0},
        {"EMAIL_PROVIDER": "unknown"},
        {
            "APP_ENV": "production",
            "EMAIL_PROVIDER": "dev",
            "JWT_SECRET_KEY": "P" * 40,
            "DATABASE_URL": "postgresql://u:p@h:5432/db",
        },
        {
            "APP_ENV": "production",
            "EMAIL_PROVIDER": "smtp",
            "SMTP_USE_TLS": False,
            "JWT_SECRET_KEY": "P" * 40,
            "DATABASE_URL": "postgresql://u:p@h:5432/db",
        },
        {"FRONTEND_BASE_URL": "ftp://diaprevent.example"},
        {"MODEL_BUNDLE_DOWNLOAD_URL": "http://insecure.example/bundle.tar.gz"},
        {"MODEL_BUNDLE_ARCHIVE_SHA256": "short"},
    ],
)
def test_settings_rejects_invalid_configuration(kwargs: dict[str, object]) -> None:
    """Invalid environment values fail validation immediately at startup."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **kwargs)


def test_structured_logger_redacts_secrets_and_medical_payloads() -> None:
    """Structured JSON log formatting redacts sensitive keys and Bearer tokens."""
    formatter = StructuredJsonFormatter()
    token = set_request_id("req_test123456")
    try:
        record = logging.LogRecord(
            name="diaprevent.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Auth check Authorization: Bearer topsecrettoken123 password=mysecret",
            args=(),
            exc_info=None,
        )
        record.email = "user@example.edu"
        record.inputs_json = {"BMI": 29}
        record.route = "/health/live"
        line = formatter.format(record)
        parsed = json.loads(line)
        assert parsed["request_id"] == "req_test123456"
        assert parsed["route"] == "/health/live"
        assert parsed["email"] == "[REDACTED]"
        assert parsed["inputs_json"] == "[REDACTED]"
        assert "topsecrettoken123" not in parsed["message"]
        assert "mysecret" not in parsed["message"]
    finally:
        reset_request_id(token)

    sanitized = sanitize_log_mapping({"api_key": "abc", "nested": {"cookie": "xyz"}, "safe": 42})
    assert sanitized == {"api_key": "[REDACTED]", "nested": {"cookie": "[REDACTED]"}, "safe": 42}


def test_database_url_normalization_and_credential_masking() -> None:
    """PostgreSQL URLs normalize to psycopg3 and passwords are always masked in logs/diagnostics."""
    cfg = Settings(
        _env_file=None,
        APP_ENV="staging",
        JWT_SECRET_KEY="S" * 40,
        DATABASE_URL="postgresql://alice:SuperSecret99@db.example.internal:5432/diaprevent",
    )
    assert cfg.DATABASE_URL is not None
    assert cfg.DATABASE_URL.startswith("postgresql+psycopg://")
    masked = mask_database_url(cfg.DATABASE_URL)
    assert masked is not None
    assert "SuperSecret99" not in masked
    assert "***" in masked

    blank_cfg = Settings(_env_file=None, DATABASE_URL="   ")
    assert blank_cfg.DATABASE_URL is None

    from app.core.logging import redact_sensitive_text

    scrubbed = redact_sensitive_text(
        "Failed on postgresql+psycopg://alice:SuperSecret99@db.example.internal:5432/diaprevent"
    )
    assert "SuperSecret99" not in scrubbed
    assert "[REDACTED]" in scrubbed


def test_phase6_email_and_bundle_settings_validation() -> None:
    """SMTP, frontend base URL, and HTTPS bundle URL settings normalize and validate cleanly."""
    cfg = Settings(
        _env_file=None,
        APP_ENV="production",
        DATABASE_URL="postgresql://u:p@db.neon.tech:5432/neondb?sslmode=require",
        JWT_SECRET_KEY="P" * 48,
        CORS_ALLOWED_ORIGINS=["https://diaprevent-web.onrender.com"],
        EMAIL_PROVIDER="smtp",
        SMTP_HOST="smtp.gmail.com",
        SMTP_PORT=587,
        SMTP_USERNAME="diaprevent.mailer@gmail.com",
        SMTP_PASSWORD="abcd efgh ijkl mnop",
        SMTP_FROM_EMAIL="diaprevent.mailer@gmail.com",
        SMTP_USE_TLS=True,
        FRONTEND_BASE_URL="https://diaprevent-web.onrender.com/",
        MODEL_BUNDLE_DOWNLOAD_URL="https://github.com/swikarb69/DiaPrevent/releases/download/v1/bundle.tar.gz",
        MODEL_BUNDLE_ARCHIVE_SHA256="a" * 64,
    )
    assert cfg.FRONTEND_BASE_URL == "https://diaprevent-web.onrender.com"
    assert cfg.MODEL_BUNDLE_ARCHIVE_SHA256 == "A" * 64
    assert cfg.DB_POOL_RECYCLE_SECONDS == 300
