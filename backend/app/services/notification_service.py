import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.logging import correlation_id_ctx
from app.domain.enums import UserRole
from app.models.activity import Activity
from app.models.audit import AuditLog
from app.models.integration import WorkspaceSettings
from app.models.lead import Lead
from app.models.notification import Notification
from app.models.outbox import OutboxEvent
from app.models.user import User, Workspace

DEFAULT_WORKSPACE_SETTINGS: dict[str, Any] = {
    "general": {
        "companyName": "LeadPilot Solutions",
        "tagline": "AI, Cloud & Product Engineering Services",
        "businessEmail": "hello@leadpilot.io",
        "timezone": "America/Los_Angeles (PST)",
        "dateFormat": "MMM dd, yyyy",
    },
    "ai": {
        "qualificationEnabled": True,
        "confidenceThreshold": 75,
        "modelDisplay": "Configured AI Provider (LangGraph)",
        "autoDraftResponses": True,
        "requireReviewBelowThreshold": True,
        "requireReviewForComplaints": True,
        "requireReviewForCustomPricing": True,
    },
    "scoring": {
        "budgetWeight": 30,
        "urgencyWeight": 25,
        "buyingIntentWeight": 25,
        "decisionMakerWeight": 12,
        "businessFitWeight": 8,
    },
    "followUpPolicies": {
        "hotLeadPolicy": "Respond within 30 minutes with consultation calendar link (human review for custom SLA/pricing).",
        "warmLeadPolicy": "Send relevant technical case study within 4 hours; schedule 48-hour follow-up reminder.",
        "coldLeadPolicy": "Enroll in bi-weekly engineering insights & architecture digest.",
        "maxTouchesPerWeek": 3,
    },
    "templates": {
        "welcome": "Hi {{first_name}}, thanks for reaching out! Our team has received your inquiry regarding {{requirement}}.",
        "hotResponse": "Hi {{first_name}}, thank you for sharing your target timeline ({{timeline}}) and scope for {{company}}. Let's schedule a 25-minute technical scoping call.",
        "warmResponse": "Hi {{first_name}}, great to hear about your plans at {{company}}. We'd love to share a relevant case study and schedule a brief intro call.",
        "coldNurture": "Hi {{first_name}}, thanks for connecting! Whenever you're ready to explore timelines or scope in more detail, feel free to reach back out.",
        "meetingInvite": "Hi {{first_name}}, looking forward to our scoping session! Please find the calendar invitation details attached.",
    },
    "privacy": {
        "maskPiiInDiagnostics": True,
        "dataRetentionDays": 365,
        "optOutRespectEnabled": True,
        "sensitiveKeywords": "HIPAA, SOC2, SLA, 99.99%, discount, refund, complaint, legal, NDA",
    },
    "scheduling": {
        "workspaceTimezone": None,
        "selectedCalendarId": None,
        "selectedCalendarName": None,
        "defaultDurationMinutes": None,
        "minDurationMinutes": 15,
        "maxDurationMinutes": 120,
        "bufferBeforeMinutes": 10,
        "bufferAfterMinutes": 10,
        "minAdvanceNoticeMinutes": 60,
        "maxAdvanceBookingDays": 30,
        "workingDays": ["monday", "tuesday", "wednesday", "thursday", "friday"],
        "workingHoursStart": "09:00",
        "workingHoursEnd": "18:00",
        "allowWeekendBooking": False,
        "maxSlotsToDisplay": 6,
        "autoSendClarification": False,
        "approvalExpiryHours": 24,
        "internalTeamAttendees": [],
    },
}


def get_workspace_settings(db: Session, workspace_id: uuid.UUID) -> dict[str, Any]:
    record = db.scalar(
        select(WorkspaceSettings).where(WorkspaceSettings.workspace_id == workspace_id)
    )
    if record is None:
        return {k: dict(v) if isinstance(v, dict) else v for k, v in DEFAULT_WORKSPACE_SETTINGS.items()}
    merged: dict[str, Any] = {}
    for k, default_val in DEFAULT_WORKSPACE_SETTINGS.items():
        saved_val = record.settings_json.get(k)
        if isinstance(default_val, dict) and isinstance(saved_val, dict):
            merged[k] = {**default_val, **saved_val}
        elif saved_val is not None:
            merged[k] = saved_val
        else:
            merged[k] = dict(default_val) if isinstance(default_val, dict) else default_val
    return merged


def resolve_company_name(
    db: Session, workspace_id: uuid.UUID, settings_json: dict[str, Any] | None = None
) -> str | None:
    """Resolve the workspace's configured company name, falling back to Workspace.name."""
    settings = settings_json if settings_json is not None else get_workspace_settings(db, workspace_id)
    configured = settings.get("general", {}).get("companyName")
    workspace_name = db.scalar(select(Workspace.name).where(Workspace.id == workspace_id))
    if isinstance(configured, str) and configured.strip():
        # Prefer actual Workspace.name if settings still hold the generic default
        if configured.strip() == DEFAULT_WORKSPACE_SETTINGS["general"]["companyName"] and workspace_name:
            return workspace_name.strip()
        return configured.strip()
    return workspace_name.strip() if isinstance(workspace_name, str) and workspace_name.strip() else None


def record_activity(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    lead_id: uuid.UUID | None,
    actor: str,
    event_type: str,
    event_label: str,
    description: str,
    result: str = "Success",
    user_id: uuid.UUID | None = None,
    model_name: str | None = None,
    prompt_version: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Activity:
    act = Activity(
        workspace_id=workspace_id,
        lead_id=lead_id,
        user_id=user_id,
        actor=actor,
        event_type=event_type,
        event_label=event_label,
        result=result,
        description=description,
        model_name=model_name,
        prompt_version=prompt_version,
        metadata_json=metadata or {},
        created_at=datetime.now(timezone.utc),
    )
    db.add(act)
    db.flush()
    return act


def record_audit_log(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    actor_label: str,
    action: str,
    entity_type: str,
    entity_id: str,
    previous_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    audit = AuditLog(
        workspace_id=workspace_id,
        actor_id=actor_id,
        actor_label=actor_label,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        previous_value=previous_value,
        new_value=new_value,
        metadata_json=metadata or {},
        correlation_id=correlation_id_ctx.get(),
        created_at=datetime.now(timezone.utc),
    )
    db.add(audit)
    db.flush()
    return audit


def enqueue_outbox_event(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    event_type: str,
    aggregate_id: str,
    payload: dict[str, Any],
) -> OutboxEvent:
    event = OutboxEvent(
        workspace_id=workspace_id,
        event_type=event_type,
        aggregate_id=aggregate_id,
        payload=payload,
        status="pending",
        retry_count=0,
        created_at=datetime.now(timezone.utc),
    )
    db.add(event)
    db.flush()
    return event


def create_notification(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    notification_type: str,
    title: str,
    description: str,
    recipient_user_id: uuid.UUID | None = None,
    related_lead_id: uuid.UUID | None = None,
    related_conversation_id: uuid.UUID | None = None,
    related_appointment_id: uuid.UUID | None = None,
    related_approval_id: uuid.UUID | None = None,
) -> Notification:
    notif = Notification(
        workspace_id=workspace_id,
        recipient_user_id=recipient_user_id,
        notification_type=notification_type,
        title=title[:200],
        description=description,
        related_lead_id=related_lead_id,
        related_conversation_id=related_conversation_id,
        related_appointment_id=related_appointment_id,
        related_approval_id=related_approval_id,
        is_read=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(notif)
    db.flush()
    return notif


def _notification_visibility_filter(user: User, db: Session):
    if user.role in {UserRole.ADMIN.value, UserRole.MANAGER.value}:
        return or_(
            Notification.recipient_user_id.is_(None),
            Notification.recipient_user_id == user.id,
        )
    owned_lead_ids = select(Lead.id).where(
        Lead.workspace_id == user.workspace_id,
        Lead.owner_id == user.id,
    )
    return or_(
        Notification.recipient_user_id == user.id,
        Notification.related_lead_id.in_(owned_lead_ids),
    )


def list_notifications(
    db: Session,
    user: User,
    *,
    unread_only: bool = False,
    limit: int = 30,
) -> tuple[list[Notification], int]:
    vis = _notification_visibility_filter(user, db)
    stmt = select(Notification).where(
        Notification.workspace_id == user.workspace_id,
        vis,
    )
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    items = list(
        db.scalars(stmt.order_by(Notification.created_at.desc()).limit(limit))
    )
    unread_count = int(
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.workspace_id == user.workspace_id,
                vis,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
    return items, unread_count


def mark_notification_read(
    db: Session, user: User, notification_id: uuid.UUID
) -> Notification | None:
    vis = _notification_visibility_filter(user, db)
    notif = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.workspace_id == user.workspace_id,
            vis,
        )
    )
    if notif is None:
        return None
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        db.flush()
    return notif


def mark_all_notifications_read(db: Session, user: User) -> int:
    vis = _notification_visibility_filter(user, db)
    unread = list(
        db.scalars(
            select(Notification).where(
                Notification.workspace_id == user.workspace_id,
                vis,
                Notification.is_read.is_(False),
            )
        )
    )
    now = datetime.now(timezone.utc)
    for item in unread:
        item.is_read = True
        item.read_at = now
    db.flush()
    return len(unread)
