"""AI Health Coach API routes (`docs/architecture/api_design.md` Section 5)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    AuthenticatedUser,
    CoachAuthorizedUser,
    get_coach_authorized_user,
    get_current_user,
)
from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_rate_limit, extract_client_ip
from app.core.security import hash_ip_address
from app.db.session import get_db
from app.schemas.coach import (
    CoachConversationCreateRequest,
    CoachConversationListResponse,
    CoachConversationOut,
    CoachMessageCreateRequest,
    CoachMessageListResponse,
    CoachMessageSendResponse,
)
from app.services.coach_service import (
    create_coach_conversation,
    get_coach_messages,
    list_coach_conversations,
    send_coach_message,
)
from app.services.llm_client import LLMClient, build_llm_client

router = APIRouter(prefix="/coach", tags=["AI Health Coach"])


def _resolve_settings(request: Request) -> Settings:
    app_settings = getattr(request.app.state, "settings", None)
    return app_settings if isinstance(app_settings, Settings) else get_settings()


def _resolve_llm_client(request: Request, settings: Settings) -> LLMClient:
    client = getattr(request.app.state, "llm_client", None)
    if client is not None:
        return client
    return build_llm_client(settings)


@router.post(
    "/conversations",
    response_model=CoachConversationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Start an AI Health Coach conversation (requires ai_coach_disclaimer consent)",
)
def create_conversation(
    payload: CoachConversationCreateRequest,
    request: Request,
    current: CoachAuthorizedUser = Depends(get_coach_authorized_user),
    db: Session = Depends(get_db),
) -> CoachConversationOut:
    """Create a coach thread after enforcing consent and optional assessment ownership."""
    client_ip = extract_client_ip(request)
    return create_coach_conversation(
        db,
        user_id=current.user.id,
        pathway_mode=current.pathway,
        payload=payload,
        ip_hash=hash_ip_address(client_ip),
    )


@router.get(
    "/conversations",
    response_model=CoachConversationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's AI Health Coach conversations",
)
def list_conversations(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CoachConversationListResponse:
    """Return owner-scoped AI Health Coach conversation list."""
    return list_coach_conversations(db, user_id=current.user.id)


@router.get(
    "/conversations/{conv_id}/messages",
    response_model=CoachMessageListResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve ordered message history and citations for a coach conversation",
)
def get_conversation_messages(
    conv_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CoachMessageListResponse:
    """Return owner-scoped messages, citations, and disclaimers or 404 NOT_FOUND."""
    return get_coach_messages(db, user_id=current.user.id, conversation_id=conv_id)


@router.post(
    "/conversations/{conv_id}/messages",
    response_model=CoachMessageSendResponse,
    status_code=status.HTTP_200_OK,
    summary="Send prompt to AI Health Coach with consent, RAG citations, and safety filters",
)
def post_conversation_message(
    conv_id: uuid.UUID,
    payload: CoachMessageCreateRequest,
    request: Request,
    current: CoachAuthorizedUser = Depends(get_coach_authorized_user),
    db: Session = Depends(get_db),
) -> CoachMessageSendResponse:
    """Enforce consent, rate limits, red-flag detection, PII minimization, and post-LLM checks."""
    settings = _resolve_settings(request)
    enforce_rate_limit(
        request,
        bucket="coach_messages",
        key=str(current.user.id),
        max_requests=settings.COACH_RATE_LIMIT_PER_HOUR,
        window_seconds=3600,
    )
    llm_client = _resolve_llm_client(request, settings)
    client_ip = extract_client_ip(request)
    return send_coach_message(
        db,
        user_id=current.user.id,
        pathway_mode=current.pathway,
        conversation_id=conv_id,
        payload=payload,
        llm_client=llm_client,
        ip_hash=hash_ip_address(client_ip),
    )
