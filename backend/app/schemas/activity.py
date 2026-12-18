from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ActivityOut(ORMModel):
    id: UUID
    workspace_id: UUID
    lead_id: UUID | None
    lead_code: str | None = None
    customer_name: str | None = None
    customer_email: str | None = None
    user_id: UUID | None
    actor: str
    event_type: str
    event_label: str
    result: str
    description: str
    model_name: str | None
    prompt_version: str | None
    metadata_json: dict[str, Any]
    created_at: datetime


class AuditLogOut(ORMModel):
    id: UUID
    workspace_id: UUID
    actor_id: UUID | None
    actor_label: str
    action: str
    entity_type: str
    entity_id: str
    previous_value: dict[str, Any] | None
    new_value: dict[str, Any] | None
    metadata_json: dict[str, Any]
    correlation_id: str | None
    created_at: datetime


class WorkflowExecutionOut(ORMModel):
    id: UUID
    workspace_id: UUID
    lead_id: UUID
    customer_name: str | None = None
    source: str | None = None
    workflow_name: str
    execution_status: str
    routed_branch: str | None
    duration_ms: int
    summary: str | None
    started_at: datetime
    completed_at: datetime | None
    error_message: str | None


class FollowUpCreate(BaseModel):
    lead_id: UUID
    task_type: str = Field(default="personalized_followup", max_length=48)
    title: str = Field(min_length=3, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)
    due_at: datetime
    assigned_to_id: UUID | None = None
    calendar_provider: str | None = None


class FollowUpOut(ORMModel):
    id: UUID
    workspace_id: UUID
    lead_id: UUID
    assigned_to_id: UUID | None
    task_type: str
    title: str
    notes: str | None
    status: str
    calendar_provider: str | None
    external_booking_id: str | None
    booking_confirmed: bool
    due_at: datetime
    completed_at: datetime | None
    created_at: datetime
