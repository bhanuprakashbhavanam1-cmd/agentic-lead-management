import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import AppException, NotFoundException
from app.domain.enums import ApprovalStatus, ApprovalType, LeadStatus
from app.models.approval import Approval
from app.models.user import User
from app.repositories.approval_repository import ApprovalRepository
from app.repositories.user_repository import UserRepository
from app.schemas.approval import (
    ApprovalDecisionRequest,
    ApprovalOut,
)
from app.services.notification_service import (
    enqueue_outbox_event,
    record_activity,
    record_audit_log,
)


def serialize_approval(a: Approval) -> ApprovalOut:
    return ApprovalOut(
        id=a.id,
        workspace_id=a.workspace_id,
        lead_id=a.lead_id,
        conversation_id=a.conversation_id,
        customer_name=a.lead.name if a.lead else "Unknown",
        company=a.lead.company if a.lead else None,
        source=a.lead.source if a.lead else "Website",
        approval_type=a.approval_type,
        reason=a.reason,
        original_message=a.original_message,
        ai_analysis=a.ai_analysis,
        ai_recommendation=a.ai_recommendation,
        suggested_response=a.suggested_response,
        confidence=a.confidence,
        status=a.status,
        assigned_to_id=a.assigned_to_id,
        assigned_to_name=a.assigned_to.full_name if a.assigned_to else None,
        reviewed_by=a.reviewed_by,
        reviewed_by_name=a.reviewer.full_name if a.reviewer else None,
        decision_reason=a.decision_reason,
        reviewed_at=a.reviewed_at,
        expires_at=a.expires_at,
        metadata_json=a.metadata_json or {},
        created_at=a.created_at,
    )


class ApprovalService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ApprovalRepository(db)

    def _get(self, workspace_id: uuid.UUID, approval_id: uuid.UUID) -> Approval:
        approval = self.repo.get_by_id(workspace_id, approval_id)
        if approval is None:
            raise NotFoundException("Approval", str(approval_id))
        return approval

    def decide(
        self,
        approval_id: uuid.UUID,
        target_status: ApprovalStatus,
        payload: ApprovalDecisionRequest,
        reviewer: User,
    ) -> Approval:
        approval = self._get(reviewer.workspace_id, approval_id)
        if approval.status not in {
            ApprovalStatus.PENDING.value,
            ApprovalStatus.NEEDS_INFORMATION.value,
        }:
            raise AppException(
                message=f"Approval '{approval.id}' has already been finalized ({approval.status})",
                status_code=409,
                code="approval_already_decided",
            )

        # Specialized server-enforced gates for Appointment Booking & Confirmation Email
        if approval.approval_type == ApprovalType.APPOINTMENT_BOOKING.value:
            from app.services.appointment_service import AppointmentService
            from app.services.scheduling_workflow_service import SchedulingWorkflowService

            appt_svc = AppointmentService(self.db)
            if target_status == ApprovalStatus.APPROVED:
                appt = appt_svc.approve_and_book(
                    approval,
                    reviewer,
                    selected_slot_id=payload.selected_slot_id,
                    decision_reason=payload.decision_reason,
                )
                SchedulingWorkflowService(self.db).resume_checkpoint_after_booking(appt)
                return self._get(reviewer.workspace_id, approval_id)
            if target_status == ApprovalStatus.REJECTED:
                appt_svc.reject_booking_approval(
                    approval, reviewer, reason=payload.decision_reason
                )
                return self._get(reviewer.workspace_id, approval_id)

        if approval.approval_type == ApprovalType.EMAIL_SEND.value:
            from app.services.appointment_service import AppointmentService
            from app.services.scheduling_workflow_service import SchedulingWorkflowService

            appt_svc = AppointmentService(self.db)
            if target_status == ApprovalStatus.APPROVED:
                appt_svc.approve_and_send_email(
                    reviewer=reviewer,
                    approval=approval,
                    edited_subject=payload.edited_subject,
                    edited_content=payload.edited_response,
                    decision_reason=payload.decision_reason,
                )
                appt_id_raw = (approval.metadata_json or {}).get("appointment_id")
                if appt_id_raw:
                    appt = appt_svc.get_appointment(
                        reviewer.workspace_id, uuid.UUID(str(appt_id_raw))
                    )
                    SchedulingWorkflowService(self.db).resume_checkpoint_after_email(
                        appt, sent=True
                    )
                return self._get(reviewer.workspace_id, approval_id)
            if target_status == ApprovalStatus.REJECTED:
                appt_svc.reject_email_approval(
                    approval, reviewer, reason=payload.decision_reason
                )
                return self._get(reviewer.workspace_id, approval_id)

        if (
            approval.approval_type == ApprovalType.ACTION_APPROVAL.value
            and (approval.metadata_json or {}).get("action") == "cancel"
            and target_status == ApprovalStatus.APPROVED
        ):
            from app.services.appointment_service import AppointmentService

            appt_id_raw = (approval.metadata_json or {}).get("appointment_id")
            if appt_id_raw:
                appt_svc = AppointmentService(self.db)
                appt = appt_svc.get_appointment(
                    reviewer.workspace_id, uuid.UUID(str(appt_id_raw))
                )
                appt_svc.cancel_appointment(
                    appt,
                    reason=payload.decision_reason or approval.reason,
                    actor=reviewer,
                )

        prev_status = approval.status
        now = datetime.now(timezone.utc)
        approval.status = target_status.value
        approval.reviewed_by = reviewer.id
        approval.reviewed_at = now
        approval.decision_reason = payload.decision_reason
        if payload.edited_response is not None:
            approval.suggested_response = payload.edited_response

        if approval.lead:
            approval.lead.human_review_required = False
            if target_status == ApprovalStatus.APPROVED:
                approval.lead.status = (
                    LeadStatus.FOLLOWUP_SCHEDULED.value
                    if approval.lead.category == "hot"
                    else LeadStatus.AI_QUALIFIED.value
                )
            elif target_status == ApprovalStatus.REJECTED:
                approval.lead.status = LeadStatus.NURTURE.value

        record_activity(
            self.db,
            workspace_id=approval.workspace_id,
            lead_id=approval.lead_id,
            user_id=reviewer.id,
            actor="Human",
            event_type="human_approval",
            event_label=f"Approval {target_status.value.replace('_', ' ').title()}",
            result="Success" if target_status == ApprovalStatus.APPROVED else "Warning",
            description=payload.decision_reason
            or f"{reviewer.full_name} marked approval as {target_status.value}.",
            metadata={"approval_id": str(approval.id), "previous_status": prev_status},
        )
        record_audit_log(
            self.db,
            workspace_id=approval.workspace_id,
            actor_id=reviewer.id,
            actor_label=reviewer.full_name,
            action=f"approval_{target_status.value}",
            entity_type="approval",
            entity_id=str(approval.id),
            previous_value={"status": prev_status},
            new_value={
                "status": target_status.value,
                "decision_reason": payload.decision_reason,
            },
        )
        if target_status == ApprovalStatus.APPROVED:
            enqueue_outbox_event(
                self.db,
                workspace_id=approval.workspace_id,
                event_type="approval.approved",
                aggregate_id=str(approval.id),
                payload={
                    "approval_id": str(approval.id),
                    "lead_id": str(approval.lead_id),
                    "dispatch_message": payload.dispatch_message,
                },
            )
        self.db.flush()
        return self._get(reviewer.workspace_id, approval_id)

    def edit_response(
        self, approval_id: uuid.UUID, suggested_response: str, editor: User
    ) -> Approval:
        approval = self._get(editor.workspace_id, approval_id)
        prev = approval.suggested_response
        approval.suggested_response = suggested_response
        record_audit_log(
            self.db,
            workspace_id=approval.workspace_id,
            actor_id=editor.id,
            actor_label=editor.full_name,
            action="approval_response_edited",
            entity_type="approval",
            entity_id=str(approval.id),
            previous_value={"suggested_response_length": len(prev)},
            new_value={"suggested_response_length": len(suggested_response)},
        )
        self.db.flush()
        return approval

    def assign(
        self, approval_id: uuid.UUID, assignee_id: uuid.UUID, actor: User
    ) -> Approval:
        approval = self._get(actor.workspace_id, approval_id)
        target = UserRepository(self.db).get_by_id(assignee_id)
        if target is None or target.workspace_id != actor.workspace_id:
            raise NotFoundException("User", str(assignee_id))
        approval.assigned_to_id = target.id
        self.db.flush()
        return self._get(actor.workspace_id, approval_id)
