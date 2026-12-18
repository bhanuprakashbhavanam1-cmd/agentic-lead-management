import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.models.message import Message
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.lead import LeadCreate
from app.services.lead_service import LeadService
from app.services.qualification_service import QualificationService
from app.utils.idempotency import record_webhook_event_if_new


class IngestionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def ingest_webhook_lead(
        self,
        *,
        provider: str,
        external_event_id: str,
        event_type: str,
        raw_payload: dict,
        lead_create: LeadCreate,
        external_conversation_id: str | None = None,
        run_sync_qualification: bool = True,
    ) -> dict:
        user_repo = UserRepository(self.db)
        ws = user_repo.get_default_workspace()
        if ws is None:
            ws = user_repo.create_workspace("LeadPilot Workspace", "leadpilot-workspace")

        webhook_event, is_new = record_webhook_event_if_new(
            self.db,
            provider=provider,
            external_event_id=external_event_id,
            event_type=event_type,
            payload=raw_payload,
            workspace_id=ws.id,
        )
        if not is_new:
            return {
                "status": "duplicate_ignored",
                "webhook_event_id": str(webhook_event.id),
            }

        # Check existing provider conversation to avoid duplicate conversation/lead
        if external_conversation_id:
            existing_conv = ConversationRepository(self.db).get_by_external_id(
                ws.id, lead_create.source.value, external_conversation_id
            )
            if existing_conv is not None:
                now = datetime.now(timezone.utc)
                self.db.add(
                    Message(
                        workspace_id=ws.id,
                        conversation_id=existing_conv.id,
                        sender_type="customer",
                        sender_name=existing_conv.lead.name if existing_conv.lead else lead_create.name,
                        content=lead_create.requirement,
                        delivery_status="received",
                        is_ai_generated=False,
                        created_at=now,
                    )
                )
                existing_conv.unread_count += 1
                existing_conv.updated_at = now
                webhook_event.processing_status = "processed"
                webhook_event.processed_at = now
                self.db.flush()

                from app.services.scheduling_workflow_service import SchedulingWorkflowService

                sched_result = SchedulingWorkflowService(self.db).process_customer_message(
                    conversation=existing_conv,
                    message_text=lead_create.requirement,
                    sender_email=lead_create.email,
                )
                return {
                    "status": "appended_to_conversation",
                    "webhook_event_id": str(webhook_event.id),
                    "conversation_id": str(existing_conv.id),
                    "scheduling": sched_result,
                }

        lead_service = LeadService(self.db)
        lead, wf, duplicates = lead_service.create_lead(
            workspace_id=ws.id,
            payload=lead_create,
            actor=None,
        )

        if external_conversation_id:
            convs = ConversationRepository(self.db).get_by_lead_id(ws.id, lead.id)
            if convs:
                convs[0].external_conversation_id = external_conversation_id

        if run_sync_qualification:
            QualificationService(self.db).qualify_lead(lead, workflow_execution=wf)

        webhook_event.processing_status = "processed"
        webhook_event.processed_at = datetime.now(timezone.utc)
        self.db.flush()

        return {
            "status": "ingested",
            "webhook_event_id": str(webhook_event.id),
            "lead_id": str(lead.id),
            "workflow_execution_id": str(wf.id),
            "potential_duplicates": len(duplicates),
        }
