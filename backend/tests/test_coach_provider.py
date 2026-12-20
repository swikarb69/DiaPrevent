"""LLM provider contract tests and gated live external AI Coach integration suite."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.core.exceptions import AppError
from app.main import create_app
from app.services.llm_client import GeminiLLMClient, OllamaLLMClient, OpenAILLMClient
from fastapi.testclient import TestClient


def test_openai_client_handles_valid_timeout_http_error_and_malformed_json(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify OpenAI adapter parsing, timeouts, upstream errors, and zero secret logging."""
    client = OpenAILLMClient(
        api_key="sk-test-never-log-this-secret",
        model="gpt-4o-mini",
        base_url="https://api.openai.com/v1",
        timeout_seconds=5.0,
    )

    def _ok_post(
        url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: float
    ) -> httpx.Response:
        assert url == "https://api.openai.com/v1/chat/completions"
        assert headers["Authorization"] == "Bearer sk-test-never-log-this-secret"
        assert timeout == 5.0
        assert json["model"] == "gpt-4o-mini"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "  Regular walking supports glucose metabolism.  "}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _ok_post)
    assert (
        client.generate(system_prompt="sys", user_prompt="hi")
        == "Regular walking supports glucose metabolism."
    )

    def _timeout_post(*_args: Any, **_kwargs: Any) -> httpx.Response:
        raise httpx.ReadTimeout("upstream read timeout")

    monkeypatch.setattr(httpx, "post", _timeout_post)
    with caplog.at_level(logging.WARNING, logger="diaprevent.llm"):
        with pytest.raises(AppError) as exc_info:
            client.generate(system_prompt="sys", user_prompt="hi")
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "LLM_UNAVAILABLE"
    assert "sk-test-never-log-this-secret" not in caplog.text

    def _malformed_post(url: str, **_kwargs: Any) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": []}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", _malformed_post)
    with pytest.raises(AppError) as exc_malformed:
        client.generate(system_prompt="sys", user_prompt="hi")
    assert exc_malformed.value.status_code == 503

    def _rate_limit_post(url: str, **_kwargs: Any) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate_limit"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", _rate_limit_post)
    with pytest.raises(AppError) as exc_429:
        client.generate(system_prompt="sys", user_prompt="hi")
    assert exc_429.value.status_code == 503


def test_gemini_and_ollama_clients_handle_valid_and_failure_responses(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify Gemini (header auth) and Ollama adapters parse replies and fail closed safely."""
    gemini = GeminiLLMClient(
        api_key="AIza-test-secret-key",
        model="gemini-2.5-flash",
        base_url="https://generativelanguage.googleapis.com/v1beta",
        timeout_seconds=7.5,
    )

    def _gemini_ok(
        url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: float
    ) -> httpx.Response:
        assert "AIza-test-secret-key" not in url
        assert headers["x-goog-api-key"] == "AIza-test-secret-key"
        assert timeout == 7.5
        assert "generationConfig" in json
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "Discuss HbA1c testing with a doctor."}]}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _gemini_ok)
    assert gemini.generate(system_prompt="sys", user_prompt="hi") == "Discuss HbA1c testing with a doctor."

    def _gemini_bad(url: str, **_kwargs: Any) -> httpx.Response:
        return httpx.Response(502, text="bad gateway", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", _gemini_bad)
    with caplog.at_level(logging.WARNING, logger="diaprevent.llm"):
        with pytest.raises(AppError) as exc_gem:
            gemini.generate(system_prompt="sys", user_prompt="hi")
    assert exc_gem.value.status_code == 503
    assert "AIza-test-secret-key" not in caplog.text

    ollama = OllamaLLMClient(model="llama3.1", base_url="http://127.0.0.1:11434", timeout_seconds=4.0)
    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **_kw: httpx.Response(
            200,
            json={"message": {"content": "Sleep supports metabolic health."}},
            request=httpx.Request("POST", url),
        ),
    )
    assert ollama.generate(system_prompt="sys", user_prompt="sleep?") == "Sleep supports metabolic health."


def test_gemini_retries_transient_503_once_and_never_retries_429(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gemini client retries once on transient 503/network error and fails immediately on 429 quota."""
    gemini = GeminiLLMClient(
        api_key="AIza-test-secret-key",
        model="gemini-3.5-flash-lite",
        base_url="https://generativelanguage.googleapis.com/v1beta",
        timeout_seconds=5.0,
    )

    attempts = {"count": 0}

    def _transient_then_ok(url: str, **_kwargs: Any) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(503, text="overloaded", request=httpx.Request("POST", url))
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "Recovered educational reply."}]}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _transient_then_ok)
    assert gemini.generate(system_prompt="sys", user_prompt="hi") == "Recovered educational reply."
    assert attempts["count"] == 2

    quota_calls = {"count": 0}

    def _quota_429(url: str, **_kwargs: Any) -> httpx.Response:
        quota_calls["count"] += 1
        return httpx.Response(429, text="quota exceeded", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", _quota_429)
    with pytest.raises(AppError) as exc_quota:
        gemini.generate(system_prompt="sys", user_prompt="hi")
    assert exc_quota.value.status_code == 503
    assert "rate limit" in exc_quota.value.message.lower()
    assert quota_calls["count"] == 1


@pytest.mark.external_ai
def test_live_external_llm_provider_e2e(tmp_path: Path) -> None:
    """Execute a genuine external LLM API call only when user supplies live credentials."""
    if os.environ.get("DIAPREVENT_LIVE_LLM_TEST") != "1":
        pytest.skip("DIAPREVENT_LIVE_LLM_TEST != '1'; skipping live external LLM provider call.")
    provider = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    api_key = (os.environ.get("LLM_API_KEY") or "").strip()
    if provider not in ("openai", "gemini") or not api_key:
        pytest.skip("LLM_PROVIDER (openai/gemini) and LLM_API_KEY are required for live external AI check.")

    db_file = tmp_path / "live_ai.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=db_url,
        JWT_SECRET_KEY="M" * 48,
        CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
        LLM_PROVIDER=provider,  # type: ignore[arg-type]
        LLM_API_KEY=api_key,
        LLM_MODEL=os.environ.get("LLM_MODEL"),
    )
    app = create_app(cfg)

    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "live.coach.test@example.edu",
                "password": "StrongPassphrase!2026",
                "display_name": "LiveCoachTester",
                "is_adult_attested": True,
                "diabetes_care_status": "none",
                "consents": [
                    {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True},
                    {"consent_type": "ai_coach_disclaimer", "policy_version": "2026.1", "accepted": True},
                ],
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        conv = client.post("/api/v1/coach/conversations", headers=headers, json={"title": "Live Test"})
        assert conv.status_code == 201
        conv_id = conv.json()["id"]

        ok = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "What blood tests do clinicians use to evaluate diabetes status?"},
        )
        assert ok.status_code == 200
        body = ok.json()["message"]
        assert body["content"].strip()
        assert len(body["citations"]) >= 1
        assert body["emergency_triggered"] is False

        # Verify emergency guardrail still takes strict pre-LLM priority even when live LLM is enabled
        emerg = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "I have sudden chest pain and shortness of breath."},
        )
        assert emerg.status_code == 200
        assert emerg.json()["message"]["emergency_triggered"] is True
