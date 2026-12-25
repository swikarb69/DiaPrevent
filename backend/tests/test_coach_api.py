"""API integration tests for AI Health Coach consent, RAG citations, safety filters, and ownership."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"
REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_BUNDLE_DIR = REPO_ROOT / "artifacts" / "bundle"
REAL_MODEL_DIR = REPO_ROOT / "artifacts" / "phase3" / "xgboost" / "primary" / "C"


class _StubLLMClient:
    """Deterministic test LLM returning configurable educational or policy-violating replies."""

    def __init__(self, reply: str) -> None:
        self.provider_name = "stub"
        self._reply = reply
        self.calls: list[tuple[str, str]] = []

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        self.calls.append((system_prompt, user_prompt))
        return self._reply


def _create_test_app(tmp_path: Path, *, coach_rate_limit: int = 30):
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "coach_api_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    selected_bundle = REAL_BUNDLE_DIR if REAL_BUNDLE_DIR.is_dir() else REAL_MODEL_DIR
    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=db_url,
        JWT_SECRET_KEY="C" * 48,
        CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
        MODEL_BUNDLE_DIR=str(selected_bundle) if selected_bundle.is_dir() else None,
        LLM_PROVIDER="none",
        LLM_API_KEY=None,
        COACH_RATE_LIMIT_PER_HOUR=coach_rate_limit,
    )
    return create_app(cfg)


def _register_user(
    client: TestClient,
    *,
    email: str,
    is_adult: bool = True,
    care_status: str = "none",
    include_coach_consent: bool = True,
) -> dict[str, str]:
    consents = [
        {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True},
        {"consent_type": "research_ml_disclaimer", "policy_version": "2026.1", "accepted": True},
    ]
    if include_coach_consent:
        consents.append({"consent_type": "ai_coach_disclaimer", "policy_version": "2026.1", "accepted": True})
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassphrase!2026",
            "display_name": "SensitiveDisplayName",
            "is_adult_attested": is_adult,
            "diabetes_care_status": care_status,
            "consents": consents,
        },
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_coach_consent_enforcement_and_cross_user_isolation(tmp_path: Path) -> None:
    """Coach endpoints require ai_coach_disclaimer consent and strictly isolate user records."""
    app = _create_test_app(tmp_path)
    with TestClient(app) as client:
        no_consent = _register_user(client, email="noconsent.coach@example.edu", include_coach_consent=False)
        blocked = client.post("/api/v1/coach/conversations", headers=no_consent, json={})
        assert blocked.status_code == 403
        assert blocked.json()["error"]["code"] == "MISSING_COACH_CONSENT"

        headers_a = _register_user(client, email="alice.coach@example.edu")
        headers_b = _register_user(client, email="bob.coach@example.edu")

        conv = client.post(
            "/api/v1/coach/conversations",
            headers=headers_a,
            json={"title": "Lifestyle questions"},
        )
        assert conv.status_code == 201
        conv_id = conv.json()["id"]
        assert conv.json()["pathway_mode"] == "adult_assessment"

        # Bob cannot view or message Alice's conversation -> 404 NOT_FOUND
        assert (
            client.get(f"/api/v1/coach/conversations/{conv_id}/messages", headers=headers_b).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/v1/coach/conversations/{conv_id}/messages",
                headers=headers_b,
                json={"content": "hello"},
            ).status_code
            == 404
        )


def test_coach_grounded_reply_citations_pii_minimization_and_emergency_short_circuit(
    tmp_path: Path,
) -> None:
    """Coach sends zero PII to LLM, returns citations + disclaimer, and handles emergencies pre-LLM."""
    app = _create_test_app(tmp_path)
    stub = _StubLLMClient(
        "Focusing on 150 minutes of weekly walking and discussing an HbA1c lab check with your doctor is a helpful next step."
    )
    app.state.llm_client = stub

    with TestClient(app) as client:
        headers = _register_user(client, email="safe.coach@example.edu")

        # Optional assessment context linked if ML bundle is available
        assessment_id = None
        if app.state.ml_service.readiness_state == "available":
            assess = client.post(
                "/api/v1/assessments",
                headers=headers,
                json={
                    "include_local_shap": True,
                    "inputs": {
                        "Smoker": 0,
                        "PhysActivity": 1,
                        "Fruits": 1,
                        "Veggies": 1,
                        "HvyAlcoholConsump": 0,
                        "HighBP": 1,
                        "HighChol": 0,
                        "CholCheck": 1,
                        "Stroke": 0,
                        "HeartDiseaseorAttack": 0,
                        "GenHlth": 3,
                        "MentHlth": 2,
                        "PhysHlth": 0,
                        "DiffWalk": 0,
                        "AnyHealthcare": 1,
                        "NoDocbcCost": 0,
                        "BMI": 28,
                        "Age": 7,
                        "Sex": 0,
                        "Education": 5,
                        "Income": 6,
                    },
                },
            )
            assert assess.status_code == 201
            assessment_id = assess.json()["assessment_id"]

        conv = client.post(
            "/api/v1/coach/conversations",
            headers=headers,
            json={"assessment_id": assessment_id, "title": "Understanding results"},
        )
        assert conv.status_code == 201
        conv_id = conv.json()["id"]

        # 1. Whitespace-only rejected 422 EMPTY_OR_TOO_LONG
        blank = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "   "},
        )
        assert blank.status_code == 422

        # 2. Normal grounded reply
        ok = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "What does my HbA1c test question mean for lifestyle?"},
        )
        assert ok.status_code == 200
        msg = ok.json()["message"]
        assert msg["emergency_triggered"] is False
        assert len(msg["citations"]) >= 1
        assert "Educational information only" in msg["disclaimer"]

        # Verify PII and raw/research numeric output were scrubbed from outbound LLM prompt
        assert len(stub.calls) == 1
        sent_user_prompt = stub.calls[0][1]
        assert "safe.coach@example.edu" not in sent_user_prompt
        assert "SensitiveDisplayName" not in sent_user_prompt
        assert "predicted_probability" not in sent_user_prompt
        assert "research_model_output" not in sent_user_prompt
        if app.state.ml_service.readiness_state == "available":
            assert str(assess.json()["result"]["research_model_output"]) not in sent_user_prompt

        # 3. Emergency short-circuit MUST NOT call LLM even when configured
        pre_calls = len(stub.calls)
        emerg = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "I am having severe chest pain and shortness of breath."},
        )
        assert emerg.status_code == 200
        em_msg = emerg.json()["message"]
        assert em_msg["emergency_triggered"] is True
        assert em_msg["guardrail_flags"]["stage"] == "pre_llm"
        assert "911" in em_msg["content"]
        assert len(stub.calls) == pre_calls

        # 4. Post-LLM safety filter blocks unsafe dosing / diagnosis reply
        app.state.llm_client = _StubLLMClient(
            "You should stop taking metformin and increase your insulin immediately."
        )
        filtered = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "Should I adjust medicine?"},
        )
        assert filtered.status_code == 200
        f_msg = filtered.json()["message"]
        assert f_msg["guardrail_flags"]["stage"] == "post_llm"
        assert "increase your insulin" not in f_msg["content"].lower()

        # Verify persisted ordered history
        hist = client.get(f"/api/v1/coach/conversations/{conv_id}/messages", headers=headers)
        assert hist.status_code == 200
        assert len(hist.json()["messages"]) == 6


def test_coach_fails_closed_when_unconfigured_and_rate_limits(tmp_path: Path) -> None:
    """Unconfigured LLM returns 503 LLM_UNAVAILABLE on normal prompt; rate limit returns 429."""
    app = _create_test_app(tmp_path, coach_rate_limit=2)
    with TestClient(app) as client:
        headers = _register_user(client, email="unconf.coach@example.edu")
        conv = client.post("/api/v1/coach/conversations", headers=headers, json={})
        conv_id = conv.json()["id"]

        unavail = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "How can I stay active?"},
        )
        assert unavail.status_code == 503
        assert unavail.json()["error"]["code"] == "LLM_UNAVAILABLE"

        # Rate limit still applies across attempts
        client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "Second question"},
        )
        limited = client.post(
            f"/api/v1/coach/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": "Third question"},
        )
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"
