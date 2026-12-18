from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import ORMModel


class AppointmentRequest(BaseModel):
    """Strict structured scheduling extraction schema validated after LLM output."""

    lead_id: str | None = None
    conversation_id: str | None = None
    intent: Literal[
        "schedule_meeting",
        "availability_response",
        "reschedule_meeting",
        "cancel_meeting",
        "general_question",
        "unrelated",
    ]
    preferred_date: str | None = None
    date_expression: str | None = None
    preferred_start_time: str | None = None
    preferred_end_time: str | None = None
    timezone: str | None = None
    meeting_duration_minutes: int | None = Field(default=None, ge=10, le=240)
    meeting_purpose: str | None = None
    preferred_days: list[str] = Field(default_factory=list)
    customer_email: str | None = None
    additional_constraints: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    requires_clarification: bool = False
    explanation: str = ""


class AppointmentSlotOut(ORMModel):
    id: UUID
    appointment_id: UUID
    start_time: datetime
    end_time: datetime
    timezone: str
    availability_status: str
    selected: bool
    expires_at: datetime | None
    created_at: datetime


class AppointmentOut(ORMModel):
    id: UUID
    workspace_id: UUID
    lead_id: UUID
    lead_name: str | None = None
    company: str | None = None
    conversation_id: UUID | None
    calendar_integration_id: UUID | None
    calendar_id: str | None
    calendar_event_id: str | None
    meeting_url: str | None
    title: str
    description: str | None
    customer_email: str | None
    start_time: datetime | None
    end_time: datetime | None
    timezone: str
    duration_minutes: int
    requested_date: str | None
    date_expression: str | None
    requested_start_time: str | None
    requested_end_time: str | None
    extraction_confidence: float
    ai_explanation: str | None
    extracted_payload: dict[str, Any] = Field(default_factory=dict)
    status: str
    booking_approval_id: UUID | None
    email_approval_id: UUID | None
    confirmation_message_id: UUID | None
    rescheduled_from_id: UUID | None
    cancellation_reason: str | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime
    slots: list[AppointmentSlotOut] = Field(default_factory=list)


class AppointmentCreateRequest(BaseModel):
    lead_id: UUID
    conversation_id: UUID | None = None
    message_text: str = Field(min_length=3, max_length=4000)
    preferred_date: str | None = None
    preferred_start_time: str | None = None
    preferred_end_time: str | None = None
    timezone: str | None = None
    duration_minutes: int | None = Field(default=None, ge=10, le=240)
    meeting_purpose: str | None = Field(default=None, max_length=240)
    customer_email: EmailStr | None = None
    idempotency_key: str | None = Field(default=None, max_length=160)


class SearchSlotsRequest(BaseModel):
    preferred_date: str | None = None
    preferred_start_time: str | None = None
    preferred_end_time: str | None = None
    timezone: str | None = None
    duration_minutes: int | None = Field(default=None, ge=10, le=240)
    search_alternative_days: int = Field(default=0, ge=0, le=14)


class SelectSlotRequest(BaseModel):
    slot_id: UUID


class RescheduleAppointmentRequest(BaseModel):
    message_text: str | None = Field(default=None, max_length=4000)
    preferred_date: str | None = None
    preferred_start_time: str | None = None
    preferred_end_time: str | None = None
    timezone: str | None = None
    duration_minutes: int | None = Field(default=None, ge=10, le=240)
    reason: str | None = Field(default=None, max_length=500)


class CancelAppointmentRequest(BaseModel):
    reason: str = Field(default="Cancelled upon request", min_length=2, max_length=500)
    require_approval: bool = False


class InboundMessageWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    provider: Literal["email", "website_chat", "website", "instagram"] = "email"
    external_event_id: str | None = Field(default=None, max_length=255)
    conversation_id: UUID | None = None
    lead_id: UUID | None = None
    sender_email: EmailStr | None = None
    sender_name: str | None = Field(default=None, max_length=160)
    subject: str | None = Field(default=None, max_length=255)
    content: str = Field(min_length=1, max_length=8000)


class CustomerReplyInput(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    sender_name: str | None = Field(default=None, max_length=160)
    sender_email: EmailStr | None = None
    external_event_id: str | None = Field(default=None, max_length=255)


class EmailApproveAndSendRequest(BaseModel):
    subject: str | None = Field(default=None, max_length=255)
    content: str | None = Field(default=None, min_length=1, max_length=12000)
    decision_reason: str | None = Field(default=None, max_length=1000)


class GoogleCalendarInfo(BaseModel):
    id: str
    summary: str
    time_zone: str
    primary: bool = False
    access_role: str = "reader"


class GoogleCalendarStatusOut(BaseModel):
    oauth_configured: bool
    connected: bool
    connection_status: str
    connected_email: str | None = None
    selected_calendar_id: str | None = None
    selected_calendar_name: str | None = None
    token_expires_at: datetime | None = None
    requires_reauth: bool = False
    last_error: str | None = None


class GoogleCalendarConnectResponse(BaseModel):
    authorization_url: str
    state: str


class GoogleCalendarSelectRequest(BaseModel):
    calendar_id: str = Field(min_length=1, max_length=255)
    calendar_name: str | None = Field(default=None, max_length=255)


class NotificationOut(ORMModel):
    id: UUID
    workspace_id: UUID
    recipient_user_id: UUID | None
    notification_type: str
    title: str
    description: str
    related_lead_id: UUID | None
    related_conversation_id: UUID | None
    related_appointment_id: UUID | None
    related_approval_id: UUID | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class NotificationListOut(BaseModel):
    items: list[NotificationOut]
    unread_count: int
