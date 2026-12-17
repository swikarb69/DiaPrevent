"""Centralized environment-driven configuration for the DiaPrevent backend."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

VALID_APP_ENVS = ("development", "test", "staging", "production")
VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
SUPPORTED_DB_BACKENDS = frozenset({"sqlite", "postgresql"})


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
    CORS_ALLOWED_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    DATABASE_URL: str | None = None
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=120)
    DB_ECHO: bool = False

    @field_validator("APP_NAME", "APP_VERSION", "HOST", mode="before")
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

    @field_validator("DATABASE_URL", mode="before")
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
            raise ValueError(
                f"Unsupported DATABASE_URL backend '{backend}'; expected sqlite or postgresql."
            )
        if backend == "postgresql" and parsed.drivername in {"postgresql", "postgres"}:
            parsed = parsed.set(drivername="postgresql+psycopg")
        return parsed.render_as_string(hide_password=False)

    @model_validator(mode="after")
    def _enforce_environment_safety(self) -> Settings:
        if self.APP_ENV == "production":
            if self.DEBUG:
                raise ValueError("DEBUG cannot be enabled when APP_ENV='production'.")
            if self.DB_ECHO:
                raise ValueError("DB_ECHO cannot be enabled when APP_ENV='production'.")
            if "*" in self.CORS_ALLOWED_ORIGINS:
                raise ValueError("Wildcard '*' CORS origin is disallowed when APP_ENV='production'.")
            if self.DATABASE_URL and make_url(self.DATABASE_URL).get_backend_name() == "sqlite":
                raise ValueError("SQLite DATABASE_URL is disallowed when APP_ENV='production'.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance loaded from environment configuration."""
    return Settings()
