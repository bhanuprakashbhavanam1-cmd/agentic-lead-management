from celery import Celery

from app.core.config import get_settings

settings = get_settings()
broker_url = settings.redis_url or "memory://"
backend_url = settings.redis_url or "cache+memory://"

celery_app = Celery(
    "leadpilot_worker",
    broker=broker_url,
    backend=backend_url,
    include=[
        "app.workers.lead_tasks",
        "app.workers.outbox_tasks",
        "app.workers.followup_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    beat_schedule={
        "process-outbox-every-30s": {
            "task": "app.workers.outbox_tasks.process_pending_outbox",
            "schedule": 30.0,
        },
        "mark-overdue-followups-every-5m": {
            "task": "app.workers.followup_tasks.flag_overdue_followups",
            "schedule": 300.0,
        },
    },
)
