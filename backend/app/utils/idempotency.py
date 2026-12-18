import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.outbox import WebhookEvent


def record_webhook_event_if_new(
    db: Session,
    provider: str,
    external_event_id: str,
    event_type: str,
    payload: dict,
    workspace_id: uuid.UUID | None = None,
) -> tuple[WebhookEvent, bool]:
    """
    Returns (event, is_new).
    If (provider, external_event_id) already exists, returns (existing_event, False).
    """
    existing = db.scalar(
        select(WebhookEvent).where(
            WebhookEvent.provider == provider,
            WebhookEvent.external_event_id == external_event_id,
        )
    )
    if existing is not None:
        return existing, False

    event = WebhookEvent(
        workspace_id=workspace_id,
        provider=provider,
        external_event_id=external_event_id,
        event_type=event_type,
        payload=payload,
        processing_status="received",
        received_at=datetime.now(timezone.utc),
    )
    db.add(event)
    db.flush()
    return event, True
