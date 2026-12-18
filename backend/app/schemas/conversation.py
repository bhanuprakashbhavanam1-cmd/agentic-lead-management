from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.enums import ConversationStatus
from app.schemas.common import ORMModel


class MessageOut(ORMModel):
    id: UUID
    conversation_id: UUID
    sender_type: str
    sender_name: str
    subject: str | None = None
    content: str
    message_type: str
    delivery_status: str
    is_ai_generated: bool
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    dispatch_external: bool = False
    from_ai_draft: bool = False


class DraftGenerateRequest(BaseModel):
    """Optional custom context overrides when generating an AI draft."""

    requirement: str | None = Field(default=None, max_length=4000)
    timeline: str | None = Field(default=None, max_length=120)
    recent_message: str | None = Field(default=None, max_length=4000)
    sender_name: str | None = Field(default=None, max_length=160)
    sender_company: str | None = Field(default=None, max_length=160)


class ConversationAssignRequest(BaseModel):
    assigned_user_id: UUID


class ConversationStatusRequest(BaseModel):
    status: ConversationStatus


class ConversationOut(ORMModel):
    id: UUID
    workspace_id: UUID
    lead_id: UUID
    customer_name: str
    company: str | None
    source: str
    external_conversation_id: str | None
    status: str
    assigned_user_id: UUID | None
    assigned_user_name: str | None = None
    unread_count: int
    opted_out: bool = False
    last_message_preview: str = ""
    last_message_at: datetime
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut] = Field(default_factory=list)
