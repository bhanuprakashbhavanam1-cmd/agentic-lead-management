import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.lead import Lead
from app.models.workflow import WorkflowExecution
from app.services.qualification_service import QualificationService
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=15,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
)
def run_lead_qualification_task(self, lead_id: str, workflow_execution_id: str | None = None) -> dict:
    db = SessionLocal()
    try:
        lead_uuid = uuid.UUID(lead_id)
        lead = db.scalar(select(Lead).where(Lead.id == lead_uuid))
        if lead is None:
            return {"status": "not_found", "lead_id": lead_id}

        wf = None
        if workflow_execution_id:
            wf = db.scalar(
                select(WorkflowExecution).where(
                    WorkflowExecution.id == uuid.UUID(workflow_execution_id)
                )
            )
        result_wf = QualificationService(db).qualify_lead(lead, workflow_execution=wf)
        db.commit()
        return {
            "status": result_wf.execution_status,
            "lead_id": lead_id,
            "score": lead.score,
            "category": lead.category,
        }
    except Exception as exc:
        db.rollback()
        if workflow_execution_id:
            wf = db.scalar(
                select(WorkflowExecution).where(
                    WorkflowExecution.id == uuid.UUID(workflow_execution_id)
                )
            )
            if wf:
                wf.execution_status = "Failed"
                wf.error_message = str(exc)
                wf.completed_at = datetime.now(timezone.utc)
                db.commit()
        raise
    finally:
        db.close()
