"""Configurable LLM provider abstraction (`U1`) with fail-closed behavior."""

from __future__ import annotations

import logging
from typing import Protocol

import httpx
from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError

logger = logging.getLogger("diaprevent.llm")


class LLMClient(Protocol):
    """Abstract interface implemented by configured cloud or optional future LLM providers."""

    provider_name: str

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        """Generate a plain-text educational response or raise `AppError(503)` on failure."""
        ...


class UnconfiguredLLMClient:
    """Fail-closed placeholder when no LLM provider/API key is configured."""

    provider_name = "none"

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:  # noqa: ARG002
        raise AppError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="LLM_UNAVAILABLE",
            message=(
                "AI Health Coach language provider is not configured on this server. "
                "Configure LLM_PROVIDER and credentials in .env to enable AI Coach replies."
            ),
        )


class OpenAILLMClient:
    """OpenAI Chat Completions provider via HTTPS (`httpx`)."""

    provider_name = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        timeout_seconds: float,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "temperature": 0.2,
            "max_tokens": 500,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            resp = httpx.post(url, headers=headers, json=payload, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Empty assistant completion.")
            return text.strip()
        except Exception as exc:
            logger.warning("OpenAI LLM request failed", extra={"reason": type(exc).__name__})
            raise AppError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="LLM_UNAVAILABLE",
                message="AI Health Coach provider is temporarily unavailable.",
            ) from exc


class GeminiLLMClient:
    """Google Gemini API provider via HTTPS (`httpx`)."""

    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        timeout_seconds: float,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        url = f"{self._base_url}/models/{self._model}:generateContent"
        headers = {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 500},
        }
        try:
            resp = httpx.post(url, headers=headers, json=payload, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(str(p.get("text", "")) for p in parts).strip()
            if not text:
                raise ValueError("Empty Gemini completion.")
            return text
        except Exception as exc:
            logger.warning("Gemini LLM request failed", extra={"reason": type(exc).__name__})
            raise AppError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="LLM_UNAVAILABLE",
                message="AI Health Coach provider is temporarily unavailable.",
            ) from exc


class OllamaLLMClient:
    """Optional future/local Ollama provider adapter (`LLM_PROVIDER=ollama`)."""

    provider_name = "ollama"

    def __init__(
        self,
        *,
        model: str,
        base_url: str,
        timeout_seconds: float,
    ) -> None:
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        url = f"{self._base_url}/api/chat"
        payload = {
            "model": self._model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            resp = httpx.post(url, json=payload, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()
            text = str(data["message"]["content"]).strip()
            if not text:
                raise ValueError("Empty Ollama completion.")
            return text
        except Exception as exc:
            logger.warning("Ollama LLM request failed", extra={"reason": type(exc).__name__})
            raise AppError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="LLM_UNAVAILABLE",
                message="AI Health Coach local provider is unavailable.",
            ) from exc


def build_llm_client(settings: Settings) -> LLMClient:
    """Instantiate configured LLM client from settings, failing closed if credentials missing."""
    provider = settings.LLM_PROVIDER
    if provider == "none":
        return UnconfiguredLLMClient()
    if provider == "ollama":
        return OllamaLLMClient(
            model=settings.LLM_MODEL or "llama3.1",
            base_url=settings.LLM_BASE_URL or "http://127.0.0.1:11434",
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )

    api_key = settings.LLM_API_KEY.get_secret_value() if settings.LLM_API_KEY else ""
    if not api_key:
        logger.warning(
            "Cloud LLM provider configured without LLM_API_KEY; failing closed",
            extra={"llm_provider": provider},
        )
        return UnconfiguredLLMClient()

    if provider == "openai":
        return OpenAILLMClient(
            api_key=api_key,
            model=settings.LLM_MODEL or "gpt-4o-mini",
            base_url=settings.LLM_BASE_URL or "https://api.openai.com/v1",
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    if provider == "gemini":
        return GeminiLLMClient(
            api_key=api_key,
            model=settings.LLM_MODEL or "gemini-2.5-flash",
            base_url=settings.LLM_BASE_URL or "https://generativelanguage.googleapis.com/v1beta",
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )

    return UnconfiguredLLMClient()
