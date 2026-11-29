from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field

from app.schemas.common import ValidationFinding


class ConversationCreateResponse(BaseModel):
    session_id: str
    state: str
    created_at: datetime
    expires_at: datetime


class ConversationMessageRequest(BaseModel):
    transcript: str = Field(..., min_length=1)
    original_transcript: str | None = None
    language_hint: str | None = None


class ConversationConfirmRequest(BaseModel):
    expected_draft_version: int
    confirmed: bool = True
    acknowledged_warning_codes: list[str] = Field(default_factory=list)


class ConversationMessageResponse(BaseModel):
    session_id: str
    intent: str
    conversation_state: str
    draft_id: int | None = None
    draft_version: int | None = None
    clarification_question: str | None = None
    structured_preview: dict[str, Any] | None = None
    validation_findings: list[ValidationFinding] = Field(default_factory=list)
    suggested_response_text: str
    requires_explicit_confirmation: bool = False
    available_actions: list[str] = Field(default_factory=list)
    query_result: dict[str, Any] | None = None
    error_details: dict[str, Any] | None = None


class ConversationStateOut(BaseModel):
    session_id: str
    state: str
    active_draft_id: int | None = None
    active_draft_version: int | None = None
    current_intent: str | None = None
    unresolved_fields: list[str] = Field(default_factory=list)
    active_clarification_question: str | None = None
    recent_sale_id: int | None = None
    created_at: datetime
    expires_at: datetime
