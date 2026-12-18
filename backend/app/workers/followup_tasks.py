from datetime import datetime, timezone

from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.integration import FollowUpTask
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.followup_tasks.flag_overdue_followups")
def flag_overdue_followups() -> dict:
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        overdue_tasks = list(
            db.scalars(
                select(FollowUpTask).where(
                    FollowUpTask.status == "Pending",
                    FollowUpTask.due_at < now,
                )
            )
        )
        for task in overdue_tasks:
            task.status = "Overdue"
        db.commit()
        return {"marked_overdue": len(overdue_tasks)}
    finally:
        db.close()
