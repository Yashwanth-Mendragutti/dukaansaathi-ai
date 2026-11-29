from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.api.voice import get_llm_provider
from app.database import get_db
from app.schemas.conversation import (
    ConversationConfirmRequest,
    ConversationCreateResponse,
    ConversationMessageRequest,
    ConversationMessageResponse,
    ConversationStateOut,
)
from app.services.ai.llm_provider import LLMProvider
from app.services.conversation_service import conversation_manager

conversations_router = APIRouter(prefix="/api/v1/conversations", tags=["Conversations"])


@conversations_router.post("", response_model=ConversationCreateResponse, status_code=201)
def create_conversation():
    return conversation_manager.create_session()


@conversations_router.get("/{session_id}", response_model=ConversationStateOut)
def get_conversation(session_id: str):
    return conversation_manager.get_session_state(session_id)


@conversations_router.post("/{session_id}/messages", response_model=ConversationMessageResponse)
def send_message(
    session_id: str,
    req: ConversationMessageRequest,
    db: Session = Depends(get_db),
    provider: LLMProvider = Depends(get_llm_provider),
):
    return conversation_manager.process_message(
        db=db,
        session_id=session_id,
        transcript=req.transcript,
        provider=provider,
        original_transcript=req.original_transcript,
    )


@conversations_router.post("/{session_id}/confirm", response_model=ConversationMessageResponse)
def confirm_conversation(
    session_id: str,
    req: ConversationConfirmRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
):
    return conversation_manager.confirm_session_draft(
        db=db,
        session_id=session_id,
        req=req,
        idempotency_key=idempotency_key or "",
    )


@conversations_router.post("/{session_id}/cancel", response_model=ConversationMessageResponse)
def cancel_conversation(
    session_id: str,
    db: Session = Depends(get_db),
):
    return conversation_manager.cancel_session_draft(db=db, session_id=session_id)
