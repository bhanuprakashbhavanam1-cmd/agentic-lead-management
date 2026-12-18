from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.integrations.teams.adapter import MicrosoftTeamsAdapter
from app.models.outbox import OutboxEvent
from app.workers.celery_app import celery_app

MAX_OUTBOX_RETRIES = 5


def dispatch_pending_outbox_events(db: Session, limit: int = 25) -> dict:
    pending = list(
        db.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.status.in_(["pending", "retry"]))
            .order_by(OutboxEvent.created_at.asc())
            .limit(limit)
        )
    )
    processed = 0
    failed = 0
    dead_lettered = 0
    teams = MicrosoftTeamsAdapter()

    for event in pending:
        try:
            if event.event_type == "approval.created" and teams.is_configured:
                teams.send_channel_alert(
                    "Approval Requested",
                    f"Approval {event.aggregate_id} requires human review.",
                )
            event.status = "processed"
            event.processed_at = datetime.now(timezone.utc)
            processed += 1
        except Exception as exc:
            event.retry_count += 1
            event.last_error = str(exc)
            if event.retry_count >= MAX_OUTBOX_RETRIES:
                event.status = "dead_letter"
                dead_lettered += 1
            else:
                event.status = "retry"
                failed += 1

    db.flush()
    return {
        "processed": processed,
        "retried": failed,
        "dead_lettered": dead_lettered,
    }


@celery_app.task(name="app.workers.outbox_tasks.process_pending_outbox")
def process_pending_outbox() -> dict:
    db = SessionLocal()
    try:
        summary = dispatch_pending_outbox_events(db)
        db.commit()
        return summary
    finally:
        db.close()
