"""Centralized environment-driven configuration for the DiaPrevent backend."""

from __future__ import annotations

import json
import secrets
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

VALID_APP_ENVS = ("development", "test", "staging", "production")
VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
SUPPORTED_DB_BACKENDS = frozenset({"sqlite", "postgresql"})
WEAK_JWT_PLACEHOLDERS = frozenset(
    {
        "secret",
        "changeme",
        "change_me",
        "change-me",
        "placeholder",
        "your-secret-here",
        "dev-secret",
        "test-secret",
    }
)


def mask_database_url(database_url: str | None) -> str | None:
    """Render a database URL with password masked for safe diagnostics."""
    if not database_url:
        return None
    try:
        return make_url(database_url).render_as_string(hide_password=True)
    except Exception:
        return "[INVALID_DATABASE_URL]"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = Field(default="DiaPrevent API", min_length=1, max_length=100)
    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    APP_VERSION: str = Field(default="0.1.0", min_length=1, max_length=40)
    API_V1_PREFIX: str = Field(default="/api/v1", min_length=2, max_length=50)
    DEBUG: bool = False
    HOST: str = Field(default="127.0.0.1", min_length=1, max_length=255)
    PORT: int = Field(default=8000, ge=1, le=65535)
    LOG_LEVEL: str = "INFO"
    TRUSTED_PROXY_COUNT: int = Field(default=0, ge=0, le=5)
    MAX_REQUEST_BODY_BYTES: int = Field(default=1_048_576, ge=4096, le=10_485_760)
    CORS_ALLOWED_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    DATABASE_URL: str | None = None
    DATABASE_URL_UNPOOLED: str | None = None
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=120)
    DB_POOL_RECYCLE_SECONDS: int = Field(default=300, ge=30, le=3600)
    DB_ECHO: bool = False

    # Authentication & Token Lifecycle Settings
    JWT_SECRET_KEY: SecretStr | None = None
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    JWT_ISSUER: str = Field(default="diaprevent-api", min_length=1, max_length=120)
    JWT_AUDIENCE: str = Field(default="diaprevent-client", min_length=1, max_length=120)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1, le=60)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=30)
    PASSWORD_RESET_EXPIRE_MINUTES: int = Field(default=15, ge=5, le=60)
    REFRESH_COOKIE_NAME: str = Field(default="diaprevent_refresh_token", min_length=1, max_length=64)
    COOKIE_SECURE: bool | None = None
    AUTH_LOGIN_RATE_LIMIT_PER_MINUTE: int = Field(default=5, ge=1, le=1000)
    AUTH_RESET_RATE_LIMIT_PER_MINUTE: int = Field(default=5, ge=1, le=1000)
    AUTH_REGISTER_RATE_LIMIT_PER_MINUTE: int = Field(default=10, ge=1, le=1000)
    AUTH_REFRESH_RATE_LIMIT_PER_MINUTE: int = Field(default=20, ge=1, le=1000)

    # Research ML Inference Bundle Settings
    MODEL_BUNDLE_DIR: str | None = None
    MODEL_BUNDLE_DOWNLOAD_URL: str | None = None
    MODEL_BUNDLE_ARCHIVE_SHA256: str | None = None
    REQUIRE_MODEL_SHA256_VERIFICATION: bool = True
    ASSESSMENT_RATE_LIMIT_PER_HOUR: int = Field(default=20, ge=1, le=1000)

    # Transactional Email / SMTP Settings (Phase 6.2)
    EMAIL_PROVIDER: Literal["auto", "disabled", "dev", "smtp"] = "auto"
    SMTP_HOST: str | None = None
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: SecretStr | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_TLS: bool = True
    SMTP_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0, le=60.0)
    FRONTEND_BASE_URL: str | None = None

    # AI Health Coach LLM Provider Settings (`U1`)
    LLM_PROVIDER: Literal["none", "openai", "gemini", "ollama"] = "none"
    LLM_API_KEY: SecretStr | None = None
    LLM_MODEL: str | None = None
    LLM_BASE_URL: str | None = None
    LLM_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0, le=60.0)
    COACH_RATE_LIMIT_PER_HOUR: int = Field(default=30, ge=1, le=1000)

    @field_validator(
        "APP_NAME", "APP_VERSION", "HOST", "JWT_ISSUER", "JWT_AUDIENCE", "REFRESH_COOKIE_NAME", mode="before"
    )
    @classmethod
    def _strip_non_empty(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Configuration string value must be a string.")
        stripped = value.strip()
        if not stripped:
            raise ValueError("Configuration string value cannot be blank.")
        return stripped

    @field_validator("APP_ENV", mode="before")
    @classmethod
    def _normalize_app_env(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("APP_ENV must be a string.")
        normalized = value.strip().lower()
        if normalized not in VALID_APP_ENVS:
            raise ValueError(f"APP_ENV must be one of {VALID_APP_ENVS}; got '{value}'.")
        return normalized

    @field_validator("API_V1_PREFIX", mode="before")
    @classmethod
    def _validate_api_prefix(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("API_V1_PREFIX must be a string.")
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'.")
        if len(cleaned) > 1 and cleaned.endswith("/"):
            cleaned = cleaned.rstrip("/")
        if cleaned == "/":
            raise ValueError("API_V1_PREFIX cannot be bare '/'.")
        return cleaned

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def _validate_log_level(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("LOG_LEVEL must be a string.")
        normalized = value.strip().upper()
        if normalized not in VALID_LOG_LEVELS:
            raise ValueError(f"LOG_LEVEL must be one of {VALID_LOG_LEVELS}; got '{value}'.")
        return normalized

    @field_validator("CORS_ALLOWED_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise ValueError("CORS_ALLOWED_ORIGINS JSON string is invalid.") from exc
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ALLOWED_ORIGINS JSON must decode to a list of strings.")
                items = parsed
            else:
                items = [part.strip() for part in raw.split(",") if part.strip()]
        elif isinstance(value, (list, tuple)):
            items = list(value)
        else:
            raise ValueError("CORS_ALLOWED_ORIGINS must be a list of origin URLs or comma-separated string.")

        validated: list[str] = []
        for origin in items:
            if not isinstance(origin, str):
                raise ValueError("Each CORS origin must be a string.")
            cleaned = origin.strip().rstrip("/")
            if cleaned == "*":
                validated.append(cleaned)
                continue
            if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
                raise ValueError(f"Invalid CORS origin '{origin}': must start with http:// or https://.")
            validated.append(cleaned)
        return validated

    @field_validator(
        "MODEL_BUNDLE_DIR",
        "MODEL_BUNDLE_DOWNLOAD_URL",
        "MODEL_BUNDLE_ARCHIVE_SHA256",
        "LLM_MODEL",
        "LLM_BASE_URL",
        "SMTP_HOST",
        "SMTP_USERNAME",
        "SMTP_FROM_EMAIL",
        "FRONTEND_BASE_URL",
        mode="before",
    )
    @classmethod
    def _clean_optional_str(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Optional configuration string value must be a string.")
        cleaned = value.strip()
        return cleaned if cleaned else None

    @field_validator("EMAIL_PROVIDER", mode="before")
    @classmethod
    def _normalize_email_provider(cls, value: object) -> str:
        if value is None:
            return "auto"
        if not isinstance(value, str):
            raise ValueError("EMAIL_PROVIDER must be a string.")
        normalized = value.strip().lower() or "auto"
        if normalized not in ("auto", "disabled", "dev", "smtp"):
            raise ValueError(f"Unsupported EMAIL_PROVIDER '{value}'.")
        return normalized

    @field_validator("FRONTEND_BASE_URL", mode="after")
    @classmethod
    def _validate_frontend_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.rstrip("/")
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("FRONTEND_BASE_URL must start with http:// or https://.")
        return cleaned

    @field_validator("MODEL_BUNDLE_DOWNLOAD_URL", mode="after")
    @classmethod
    def _validate_model_bundle_download_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.startswith("https://"):
            raise ValueError("MODEL_BUNDLE_DOWNLOAD_URL must use HTTPS.")
        return value

    @field_validator("MODEL_BUNDLE_ARCHIVE_SHA256", mode="after")
    @classmethod
    def _validate_archive_sha256(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.upper()
        if len(normalized) != 64 or any(c not in "0123456789ABCDEF" for c in normalized):
            raise ValueError("MODEL_BUNDLE_ARCHIVE_SHA256 must be a valid 64-character SHA-256 hex digest.")
        return normalized

    @field_validator("LLM_PROVIDER", mode="before")
    @classmethod
    def _normalize_llm_provider(cls, value: object) -> str:
        if value is None:
            return "none"
        if not isinstance(value, str):
            raise ValueError("LLM_PROVIDER must be a string.")
        normalized = value.strip().lower() or "none"
        if normalized not in ("none", "openai", "gemini", "ollama"):
            raise ValueError(f"Unsupported LLM_PROVIDER '{value}'.")
        return normalized

    @field_validator("LLM_API_KEY", "SMTP_PASSWORD", mode="before")
    @classmethod
    def _clean_optional_secret(cls, value: object) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value() if isinstance(value, SecretStr) else value
        if not isinstance(raw, str):
            raise ValueError("Secret configuration value must be a string.")
        stripped = raw.strip()
        return SecretStr(stripped) if stripped else None

    @field_validator("DATABASE_URL", "DATABASE_URL_UNPOOLED", mode="before")
    @classmethod
    def _validate_database_url(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("DATABASE_URL must be a connection string.")
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            parsed: URL = make_url(cleaned)
        except Exception as exc:
            raise ValueError("DATABASE_URL is not a valid SQLAlchemy database URL.") from exc

        backend = parsed.get_backend_name()
        if backend not in SUPPORTED_DB_BACKENDS:
            raise ValueError(f"Unsupported DATABASE_URL backend '{backend}'; expected sqlite or postgresql.")
        if backend == "postgresql" and parsed.drivername in {"postgresql", "postgres"}:
            parsed = parsed.set(drivername="postgresql+psycopg")
        return parsed.render_as_string(hide_password=False)

    @field_validator("JWT_SECRET_KEY", mode="before")
    @classmethod
    def _validate_jwt_secret(cls, value: object) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value() if isinstance(value, SecretStr) else value
        if not isinstance(raw, str):
            raise ValueError("JWT_SECRET_KEY must be a string.")
        stripped = raw.strip()
        if not stripped:
            return None
        if stripped.lower() in WEAK_JWT_PLACEHOLDERS:
            raise ValueError("JWT_SECRET_KEY cannot use a placeholder or weak value.")
        if len(stripped) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long.")
        return SecretStr(stripped)

    @model_validator(mode="after")
    def _enforce_environment_safety(self) -> Settings:
        if self.APP_ENV in ("staging", "production"):
            if self.JWT_SECRET_KEY is None:
                raise ValueError("JWT_SECRET_KEY must be explicitly configured in staging/production.")
            if self.COOKIE_SECURE is False:
                raise ValueError("COOKIE_SECURE cannot be disabled in staging/production.")
            if self.EMAIL_PROVIDER == "dev":
                raise ValueError("EMAIL_PROVIDER='dev' is disallowed in staging/production.")
            if self.EMAIL_PROVIDER == "smtp" and not self.SMTP_USE_TLS:
                raise ValueError(
                    "SMTP_USE_TLS cannot be disabled when EMAIL_PROVIDER='smtp' in staging/production."
                )

        if self.APP_ENV == "production":
            if self.DEBUG:
                raise ValueError("DEBUG cannot be enabled when APP_ENV='production'.")
            if self.DB_ECHO:
                raise ValueError("DB_ECHO cannot be enabled when APP_ENV='production'.")
            if "*" in self.CORS_ALLOWED_ORIGINS:
                raise ValueError("Wildcard '*' CORS origin is disallowed when APP_ENV='production'.")
            if not self.DATABASE_URL:
                raise ValueError("DATABASE_URL must be explicitly configured when APP_ENV='production'.")
            if make_url(self.DATABASE_URL).get_backend_name() == "sqlite":
                raise ValueError("SQLite DATABASE_URL is disallowed when APP_ENV='production'.")

        if self.JWT_SECRET_KEY is None:
            # Generate an ephemeral CSPRNG signing key in memory for dev/test when unset.
            self.JWT_SECRET_KEY = SecretStr(secrets.token_urlsafe(48))

        if self.COOKIE_SECURE is None:
            self.COOKIE_SECURE = self.APP_ENV in ("staging", "production")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance loaded from environment configuration."""
    return Settings()
