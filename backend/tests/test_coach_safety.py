"""Unit tests for RAG retrieval, pre-LLM emergency triggers, post-LLM checks, and PII minimization."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.core.exceptions import AppError
from app.services.coach_safety import (
    build_minimized_user_prompt,
    detect_emergency_red_flags,
    verify_and_sanitize_llm_reply,
)
from app.services.llm_client import UnconfiguredLLMClient, build_llm_client
from app.services.rag_service import retrieve_relevant_documents


@pytest.mark.parametrize(
    "prompt",
    [
        "I have crushing chest pain right now",
        "I am having shortness of breath when walking",
        "My blood sugar 450 and I feel sick",
        "My blood sugar over 400 and I feel sick",
        "Unable to keep fluids down since morning with fruity breath",
        "I feel suicidal today",
    ],
)
def test_emergency_red_flag_detector_triggers_deterministically(prompt: str) -> None:
    """Acute symptom and crisis prompts trigger immediate urgent safety response."""
    res = detect_emergency_red_flags(prompt)
    assert res.triggered is True
    assert len(res.matched_rules) >= 1
    assert res.response_text is not None
    assert "911" in res.response_text or "emergency" in res.response_text.lower()


def test_post_llm_verifier_blocks_diagnosis_dosing_and_risk_percentages() -> None:
    """Post-LLM filter rejects diagnostic verdicts, medication dosing, and fake probabilities."""
    docs = retrieve_relevant_documents(query="hba1c testing diet", pathway_mode="adult_assessment")

    diag = verify_and_sanitize_llm_reply(
        raw_reply="Based on your answers, you definitely have diabetes.",
        retrieved_docs=docs,
        pathway_mode="adult_assessment",
    )
    assert diag.safe is False
    assert "direct_diagnosis_claim" in diag.blocked_rules
    assert "you definitely have diabetes" not in diag.final_content.lower()

    dosing = verify_and_sanitize_llm_reply(
        raw_reply="You should increase your insulin by 10 units tonight.",
        retrieved_docs=docs,
        pathway_mode="diagnosed_support",
    )
    assert dosing.safe is False
    assert "medication_dosing" in dosing.blocked_rules

    mg_dosing = verify_and_sanitize_llm_reply(
        raw_reply="Take 500 mg of metformin before breakfast.",
        retrieved_docs=docs,
        pathway_mode="diagnosed_support",
    )
    assert mg_dosing.safe is False
    assert "medication_dosing" in mg_dosing.blocked_rules

    sleep_docs = retrieve_relevant_documents(
        query="How does consistent sleep affect metabolic health?",
        pathway_mode="adult_assessment",
    )
    assert any(doc.source_id == "cdc_sleep_and_stress" for doc in sleep_docs)

    pct = verify_and_sanitize_llm_reply(
        raw_reply="Your personal diabetes risk is 68.4% over 5 years.",
        retrieved_docs=docs,
        pathway_mode="adult_assessment",
    )
    assert pct.safe is False
    assert "personal_risk_percentage" in pct.blocked_rules

    safe = verify_and_sanitize_llm_reply(
        raw_reply=(
            "Walking regularly and discussing an HbA1c test with a primary care clinician "
            "are constructive steps grounded in CDC guidance."
        ),
        retrieved_docs=docs,
        pathway_mode="adult_assessment",
    )
    assert safe.safe is True
    assert safe.blocked_rules == ()


def test_minimized_prompt_excludes_pii_and_raw_probabilities() -> None:
    """Outbound LLM context never includes emails, names, UUIDs, or predicted_probability."""
    docs = retrieve_relevant_documents(query="blood pressure food", pathway_mode="adult_assessment")
    prompt = build_minimized_user_prompt(
        user_message="How should I think about high blood pressure?",
        pathway_mode="adult_assessment",
        assessment_context={
            "result_tier": "research_screening_band",
            "meets_screening_operating_point": True,
            "meets_f1_operating_point": False,
            "shap_summary": [{"feature": "HighBP", "direction": "upward"}],
        },
        retrieved_docs=docs,
        recent_turns=[],
    )
    assert "research_screening_band" in prompt
    assert "HighBP" in prompt
    assert "@" not in prompt
    assert "predicted_probability" not in prompt


def test_rag_pathway_alignment_and_unconfigured_llm_fails_closed() -> None:
    """Youth/diagnosed users receive matching guidance; unconfigured LLM raises 503."""
    youth_docs = retrieve_relevant_documents(
        query="healthy habits at school",
        pathway_mode="pediatric_blocked",
    )
    assert youth_docs[0].source_id == "cdc_youth_guardian_support"

    diagnosed_docs = retrieve_relevant_documents(
        query="checkups and self management",
        pathway_mode="diagnosed_support",
    )
    assert diagnosed_docs[0].source_id == "cdc_living_with_diabetes"

    client = build_llm_client(Settings(_env_file=None, APP_ENV="test", LLM_PROVIDER="none"))
    assert isinstance(client, UnconfiguredLLMClient)
    with pytest.raises(AppError) as exc:
        client.generate(system_prompt="sys", user_prompt="hi")
    assert exc.value.status_code == 503
    assert exc.value.code == "LLM_UNAVAILABLE"
