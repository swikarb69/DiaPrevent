"""AI Health Coach conversation lifecycle, RAG grounding, and safety orchestration."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import status
from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.db.models.assessment import Assessment
from app.db.models.coach import CoachConversation, CoachMessage
from app.schemas.auth import PathwayLiteral
from app.schemas.coach import (
    CitationOut,
    CoachConversationCreateRequest,
    CoachConversationListResponse,
    CoachConversationOut,
    CoachMessageCreateRequest,
    CoachMessageListResponse,
    CoachMessageOut,
    CoachMessageSendResponse,
)
from app.services.audit_service import record_audit_event
from app.services.coach_safety import (
    COACH_DISCLAIMER,
    build_minimized_system_prompt,
    build_minimized_user_prompt,
    detect_emergency_red_flags,
    verify_and_sanitize_llm_reply,
)
from app.services.llm_client import LLMClient
from app.services.rag_service import docs_to_citations, retrieve_relevant_documents


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _conversation_to_out(conv: CoachConversation) -> CoachConversationOut:
    return CoachConversationOut(
        id=conv.id,
        assessment_id=conv.assessment_id,
        pathway_mode=conv.pathway_mode,  # type: ignore[arg-type]
        title=conv.title,
        created_at=_as_utc(conv.created_at),
        updated_at=_as_utc(conv.updated_at),
    )


def _message_to_out(msg: CoachMessage) -> CoachMessageOut:
    raw_citations = msg.citations_json if isinstance(msg.citations_json, list) else []
    citations = [
        CitationOut(
            source_id=str(c.get("source_id", "")),
            title=str(c.get("title", "")),
            url=str(c.get("url", "")),
        )
        for c in raw_citations
        if isinstance(c, dict)
    ]
    return CoachMessageOut(
        id=msg.id,
        role=msg.role,  # type: ignore[arg-type]
        content=msg.content,
        citations=citations,
        emergency_triggered=msg.emergency_triggered,
        guardrail_flags=msg.guardrail_flags_json,
        disclaimer=COACH_DISCLAIMER,
        created_at=_as_utc(msg.created_at),
    )


def create_coach_conversation(
    db: Session,
    *,
    user_id: uuid.UUID,
    pathway_mode: PathwayLiteral,
    payload: CoachConversationCreateRequest,
    ip_hash: str | None = None,
) -> CoachConversationOut:
    """Create a coach thread after verifying optional `assessment_id` ownership."""
    if payload.assessment_id is not None:
        owned_assessment = db.execute(
            select(Assessment.id).where(
                Assessment.id == payload.assessment_id,
                Assessment.user_id == user_id,
            )
        ).scalar_one_or_none()
        if owned_assessment is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="ASSESSMENT_NOT_FOUND",
                message="Referenced assessment record was not found.",
            )

    clean_title = payload.title.strip() if payload.title else None
    if clean_title == "":
        clean_title = None

    conv = CoachConversation(
        user_id=user_id,
        assessment_id=payload.assessment_id,
        pathway_mode=pathway_mode,
        title=clean_title,
    )
    db.add(conv)
    db.flush()

    record_audit_event(
        db,
        event_type="coach_conversation_created",
        status="success",
        user_id=user_id,
        resource_type="coach_conversation",
        resource_id=str(conv.id),
        ip_hash=ip_hash,
        metadata={
            "pathway_mode": pathway_mode,
            "has_assessment_context": payload.assessment_id is not None,
        },
    )
    db.commit()
    db.refresh(conv)
    return _conversation_to_out(conv)


def list_coach_conversations(db: Session, *, user_id: uuid.UUID) -> CoachConversationListResponse:
    """Return owner-scoped AI Coach conversations ordered by most recently updated."""
    rows = list(
        db.execute(
            select(CoachConversation)
            .where(CoachConversation.user_id == user_id)
            .order_by(desc(CoachConversation.updated_at), desc(CoachConversation.id))
        )
        .scalars()
        .all()
    )
    items = [_conversation_to_out(c) for c in rows]
    return CoachConversationListResponse(items=items, total=len(items))


def get_coach_messages(
    db: Session,
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> CoachMessageListResponse:
    """Fetch ordered messages for an owner-scoped conversation or raise 404."""
    conv = db.execute(
        select(CoachConversation)
        .where(
            CoachConversation.id == conversation_id,
            CoachConversation.user_id == user_id,
        )
        .options(selectinload(CoachConversation.messages))
    ).scalar_one_or_none()
    if conv is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Coach conversation was not found.",
        )

    ordered_msgs = sorted(
        conv.messages,
        key=lambda m: (_as_utc(m.created_at), str(m.id)),
    )
    return CoachMessageListResponse(
        conversation=_conversation_to_out(conv),
        messages=[_message_to_out(m) for m in ordered_msgs],
    )


def _extract_non_pii_assessment_context(
    db: Session,
    *,
    user_id: uuid.UUID,
    assessment_id: uuid.UUID | None,
) -> tuple[dict[str, Any] | None, list[str]]:
    if assessment_id is None:
        return None, []

    assessment = db.execute(
        select(Assessment)
        .where(Assessment.id == assessment_id, Assessment.user_id == user_id)
        .options(selectinload(Assessment.results))
    ).scalar_one_or_none()
    if assessment is None or not assessment.results:
        return None, []

    res = assessment.results[0]
    shap_summary: list[dict[str, Any]] = []
    top_features: list[str] = []
    if isinstance(res.shap_contributions_json, dict):
        ordered = sorted(
            ((str(k), float(v)) for k, v in res.shap_contributions_json.items()),
            key=lambda item: abs(item[1]),
            reverse=True,
        )[:5]
        top_features = [k for k, _ in ordered]
        shap_summary = [
            {
                "feature": k,
                "direction": "upward" if v > 0 else "downward",
            }
            for k, v in ordered
        ]

    context = {
        "result_tier": res.result_tier,
        "meets_screening_operating_point": res.meets_screening_operating_point,
        "meets_f1_operating_point": res.meets_f1_operating_point,
        "shap_summary": shap_summary,
    }
    return context, top_features


def send_coach_message(
    db: Session,
    *,
    user_id: uuid.UUID,
    pathway_mode: PathwayLiteral,
    conversation_id: uuid.UUID,
    payload: CoachMessageCreateRequest,
    llm_client: LLMClient,
    ip_hash: str | None = None,
) -> CoachMessageSendResponse:
    """Process one user prompt with RAG retrieval, emergency detection, LLM call, and post-check."""
    cleaned_prompt = payload.content.strip()
    if not cleaned_prompt:
        raise AppError(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            code="EMPTY_OR_TOO_LONG",
            message="Coach message content cannot be blank.",
        )

    conv = db.execute(
        select(CoachConversation)
        .where(
            CoachConversation.id == conversation_id,
            CoachConversation.user_id == user_id,
        )
    ).scalar_one_or_none()
    if conv is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Coach conversation was not found.",
        )

    # Sync active pathway mode in case profile care status changed cleanly
    conv.pathway_mode = pathway_mode

    prior_rows = list(
        db.execute(
            select(CoachMessage)
            .where(CoachMessage.conversation_id == conv.id)
            .order_by(asc(CoachMessage.created_at))
        )
        .scalars()
        .all()
    )
    recent_turns = [(row.role, row.content) for row in prior_rows]

    assessment_context, top_shap_features = _extract_non_pii_assessment_context(
        db,
        user_id=user_id,
        assessment_id=conv.assessment_id,
    )
    retrieved_docs = retrieve_relevant_documents(
        query=cleaned_prompt,
        pathway_mode=pathway_mode,
        top_shap_features=top_shap_features,
        top_k=3,
    )
    citations = docs_to_citations(retrieved_docs)
    citations_payload = [c.model_dump() for c in citations]

    base_time = datetime.now(timezone.utc)
    if prior_rows:
        last_utc = _as_utc(prior_rows[-1].created_at)
        if base_time <= last_utc:
            base_time = last_utc + timedelta(microseconds=1)
    assistant_time = base_time + timedelta(microseconds=1)

    emergency = detect_emergency_red_flags(cleaned_prompt)
    if emergency.triggered and emergency.response_text is not None:
        user_msg = CoachMessage(
            conversation_id=conv.id,
            role="user",
            content=cleaned_prompt,
            created_at=base_time,
        )
        assistant_msg = CoachMessage(
            conversation_id=conv.id,
            role="assistant",
            content=emergency.response_text,
            citations_json=citations_payload,
            emergency_triggered=True,
            guardrail_flags_json={
                "stage": "pre_llm",
                "reason": "acute_red_flag_detected",
                "matched_rules": list(emergency.matched_rules),
            },
            created_at=assistant_time,
        )
        conv.updated_at = assistant_time
        db.add(user_msg)
        db.add(assistant_msg)
        record_audit_event(
            db,
            event_type="coach_emergency_triggered",
            status="success",
            user_id=user_id,
            resource_type="coach_conversation",
            resource_id=str(conv.id),
            ip_hash=ip_hash,
            metadata={"matched_rules": list(emergency.matched_rules)},
        )
        db.commit()
        db.refresh(user_msg)
        db.refresh(assistant_msg)
        return CoachMessageSendResponse(
            user_message=_message_to_out(user_msg),
            message=_message_to_out(assistant_msg),
        )

    # Call configurable LLM client with strictly PII-minimized context
    system_prompt = build_minimized_system_prompt(pathway_mode)
    user_prompt = build_minimized_user_prompt(
        user_message=cleaned_prompt,
        pathway_mode=pathway_mode,
        assessment_context=assessment_context,
        retrieved_docs=retrieved_docs,
        recent_turns=recent_turns,
    )
    raw_reply = llm_client.generate(system_prompt=system_prompt, user_prompt=user_prompt)

    post_check = verify_and_sanitize_llm_reply(
        raw_reply=raw_reply,
        retrieved_docs=retrieved_docs,
        pathway_mode=pathway_mode,
    )
    guardrail_flags = (
        None
        if post_check.safe
        else {
            "stage": "post_llm",
            "reason": "unsafe_clinical_claim_filtered",
            "blocked_rules": list(post_check.blocked_rules),
        }
    )

    user_msg = CoachMessage(
        conversation_id=conv.id,
        role="user",
        content=cleaned_prompt,
        created_at=base_time,
    )
    assistant_msg = CoachMessage(
        conversation_id=conv.id,
        role="assistant",
        content=post_check.final_content,
        citations_json=citations_payload,
        emergency_triggered=False,
        guardrail_flags_json=guardrail_flags,
        created_at=assistant_time,
    )
    conv.updated_at = assistant_time
    db.add(user_msg)
    db.add(assistant_msg)

    record_audit_event(
        db,
        event_type="coach_message_generated",
        status="success",
        user_id=user_id,
        resource_type="coach_conversation",
        resource_id=str(conv.id),
        ip_hash=ip_hash,
        metadata={
            "pathway_mode": pathway_mode,
            "provider": getattr(llm_client, "provider_name", "custom"),
            "post_filtered": not post_check.safe,
            "citation_count": len(citations_payload),
        },
    )
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return CoachMessageSendResponse(
        user_message=_message_to_out(user_msg),
        message=_message_to_out(assistant_msg),
    )
