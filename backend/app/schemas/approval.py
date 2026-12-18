from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ApprovalDecisionRequest(BaseModel):
    decision_reason: str | None = Field(default=None, max_length=1000)
    edited_response: str | None = Field(default=None, max_length=4000)
    edited_subject: str | None = Field(default=None, max_length=255)
    selected_slot_id: UUID | None = None
    dispatch_message: bool = False


class ApprovalEditRequest(BaseModel):
    suggested_response: str = Field(min_length=1, max_length=4000)


class ApprovalAssignRequest(BaseModel):
    assigned_to_id: UUID


class ApprovalOut(ORMModel):
    id: UUID
    workspace_id: UUID
    lead_id: UUID
    conversation_id: UUID | None
    customer_name: str
    company: str | None
    source: str
    approval_type: str
    reason: str
    original_message: str
    ai_analysis: str
    ai_recommendation: str
    suggested_response: str
    confidence: float
    status: str
    assigned_to_id: UUID | None
    assigned_to_name: str | None = None
    reviewed_by: UUID | None
    reviewed_by_name: str | None = None
    decision_reason: str | None
    reviewed_at: datetime | None
    expires_at: datetime | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
