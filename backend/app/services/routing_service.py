from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.domain.enums import ApprovalStatus, LeadCategory, LeadStatus
from app.models.approval import Approval
from app.models.integration import FollowUpTask
from app.models.lead import Lead
from app.services.notification_service import enqueue_outbox_event, record_activity
from app.services.scoring_service import DeterministicScoreResult


def apply_routing_decision(
    db: Session,
    *,
    lead: Lead,
    score_result: DeterministicScoreResult,
    suggested_response: str,
    conversation_id=None,
) -> tuple[str, Approval | None]:
    """
    Applies deterministic decision routing:
    - Human Review Required -> Pending Approval + Approval record
    - Hot Lead -> Priority Follow-up + FollowUpTask
    - Warm Lead -> Personalized Follow-up + FollowUpTask
    - Cold Lead -> Nurture + FollowUpTask
    Never dispatches external messages automatically.
    """
    now = datetime.now(timezone.utc)
    created_approval: Approval | None = None

    if score_result.human_review_required:
        lead.status = LeadStatus.PENDING_APPROVAL.value
        lead.human_review_required = True
        routed_branch = "Human Review"

        created_approval = Approval(
            workspace_id=lead.workspace_id,
            lead_id=lead.id,
            conversation_id=conversation_id,
            approval_type=score_result.approval_type or "action_approval",
            reason=score_result.human_review_reason or "Human review required by policy",
            original_message=lead.requirement,
            ai_analysis=score_result.explanation,
            ai_recommendation=lead.recommended_action or "Review before sending customer response",
            suggested_response=suggested_response,
            confidence=lead.confidence,
            status=ApprovalStatus.PENDING.value,
            assigned_to_id=lead.owner_id,
            created_at=now,
        )
        db.add(created_approval)
        db.flush()

        record_activity(
            db,
            workspace_id=lead.workspace_id,
            lead_id=lead.id,
            actor="System",
            event_type="routing_decision",
            event_label="Routed to Approval Center",
            result="Requires Review",
            description=created_approval.reason,
            metadata={"approval_id": str(created_approval.id), "branch": routed_branch},
        )
        enqueue_outbox_event(
            db,
            workspace_id=lead.workspace_id,
            event_type="approval.created",
            aggregate_id=str(created_approval.id),
            payload={"lead_id": str(lead.id), "approval_id": str(created_approval.id)},
        )
        return routed_branch, created_approval

    lead.human_review_required = False
    lead.status = (
        LeadStatus.NURTURE.value
        if score_result.category == LeadCategory.COLD
        else LeadStatus.AI_QUALIFIED.value
    )

    if score_result.category == LeadCategory.HOT:
        routed_branch = "Hot Lead"
        task_type = "consultation_booking"
        title = f"Priority consultation follow-up for {lead.name}"
        due_at = now + timedelta(hours=2)
    elif score_result.category == LeadCategory.WARM:
        routed_branch = "Warm Lead"
        task_type = "personalized_followup"
        title = f"Personalized discovery & case study for {lead.name}"
        due_at = now + timedelta(days=1)
    else:
        routed_branch = "Cold Lead"
        task_type = "nurture_cadence"
        title = f"Enroll {lead.name} in long-term nurture"
        due_at = now + timedelta(days=7)

    task = FollowUpTask(
        workspace_id=lead.workspace_id,
        lead_id=lead.id,
        assigned_to_id=lead.owner_id,
        task_type=task_type,
        title=title,
        notes=lead.recommended_action,
        status="Pending",
        due_at=due_at,
    )
    db.add(task)
    db.flush()

    record_activity(
        db,
        workspace_id=lead.workspace_id,
        lead_id=lead.id,
        actor="System",
        event_type="routing_decision",
        event_label=f"Routed to {routed_branch}",
        result="Success",
        description=f"Scheduled '{title}'.",
        metadata={"branch": routed_branch, "followup_task_id": str(task.id)},
    )
    return routed_branch, None
