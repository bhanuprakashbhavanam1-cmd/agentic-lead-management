import time
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.agents.graph import build_qualification_graph, get_configured_provider
from app.agents.providers.base import BaseAIProvider
from app.domain.enums import ConversationStatus, MessageSenderType, WorkflowExecutionStatus
from app.models.conversation import Conversation
from app.models.lead import Lead
from app.models.message import Message
from app.models.workflow import WorkflowExecution
from app.repositories.conversation_repository import ConversationRepository
from app.services.notification_service import (
    get_workspace_settings,
    record_activity,
    record_audit_log,
    resolve_company_name,
)
from app.services.routing_service import apply_routing_decision
from app.services.scoring_service import DeterministicScoreResult
from app.domain.enums import LeadCategory


class QualificationService:
    def __init__(self, db: Session, provider: BaseAIProvider | None = None) -> None:
        self.db = db
        self.provider = provider or get_configured_provider()

    def qualify_lead(
        self,
        lead: Lead,
        *,
        workflow_execution: WorkflowExecution | None = None,
    ) -> WorkflowExecution:
        started = time.perf_counter()
        settings_json = get_workspace_settings(self.db, lead.workspace_id)
        sender_company = resolve_company_name(self.db, lead.workspace_id, settings_json)
        sender_name = lead.owner.full_name if getattr(lead, "owner", None) else None

        if workflow_execution is None:
            workflow_execution = WorkflowExecution(
                workspace_id=lead.workspace_id,
                lead_id=lead.id,
                workflow_name="Native Lead Qualification Pipeline",
                execution_status=WorkflowExecutionStatus.RUNNING.value,
                started_at=datetime.now(timezone.utc),
            )
            self.db.add(workflow_execution)
            self.db.flush()
        else:
            workflow_execution.execution_status = WorkflowExecutionStatus.RUNNING.value

        graph = build_qualification_graph(self.provider)
        config = {"configurable": {"thread_id": f"lead-{lead.id}"}}

        try:
            final_state = graph.invoke(
                {
                    "lead_id": str(lead.id),
                    "workspace_id": str(lead.workspace_id),
                    "customer_name": lead.name,
                    "email": lead.email,
                    "phone": lead.phone,
                    "company": lead.company,
                    "location": lead.location,
                    "source": lead.source,
                    "raw_requirement": lead.requirement,
                    "budget": lead.budget,
                    "timeline": lead.timeline,
                    "sender_name": sender_name,
                    "sender_company": sender_company,
                    "settings_json": settings_json,
                },
                config=config,
            )
        except Exception as exc:
            workflow_execution.execution_status = WorkflowExecutionStatus.FAILED.value
            workflow_execution.error_message = str(exc)
            workflow_execution.completed_at = datetime.now(timezone.utc)
            workflow_execution.duration_ms = int((time.perf_counter() - started) * 1000)
            record_activity(
                self.db,
                workspace_id=lead.workspace_id,
                lead_id=lead.id,
                actor="System",
                event_type="system_error",
                event_label="Qualification Workflow Failed",
                result="Error",
                description=str(exc),
            )
            self.db.flush()
            return workflow_execution

        structured = final_state.get("structured_output") or {}
        lead.category = str(final_state.get("final_category", "warm"))
        lead.score = int(final_state.get("final_score", 55))
        lead.confidence = float(structured.get("confidence", 0.65))
        lead.qualification_reason = str(final_state.get("explanation", ""))
        lead.recommended_action = structured.get("recommended_action")
        lead.scoring_rule_version = str(final_state.get("scoring_rule_version", "rules-v1.0"))
        lead.ai_model_name = str(final_state.get("model_name", "fallback"))
        lead.ai_prompt_version = str(final_state.get("prompt_version", "qual-prompt-2026.12"))
        if structured.get("decision_maker") is not None:
            lead.decision_maker = bool(structured["decision_maker"])
            lead.decision_maker_status = (
                "Confirmed Decision Maker"
                if lead.decision_maker
                else "Influencer / Evaluator"
            )
        if not lead.budget and structured.get("budget"):
            lead.budget = str(structured["budget"])[:120]
        if not lead.timeline and structured.get("timeline"):
            lead.timeline = str(structured["timeline"])[:120]

        lead.qualification_signals = {
            "signals": structured.get("signals", []),
            "missing_information": structured.get("missing_information", []),
            "is_complaint": bool(structured.get("is_complaint", False)),
            "requests_human": bool(structured.get("requests_human", False)),
            "contains_sensitive_or_legal": bool(structured.get("contains_sensitive_or_legal", False)),
            "validation_errors": final_state.get("validation_errors", []),
        }

        record_activity(
            self.db,
            workspace_id=lead.workspace_id,
            lead_id=lead.id,
            actor="AI",
            event_type="ai_qualification",
            event_label=f"Lead Qualified ({lead.category.upper()} · {lead.score}/100)",
            result="Requires Review" if final_state.get("human_review_required") else "Success",
            description=lead.qualification_reason or "AI qualification completed.",
            model_name=lead.ai_model_name,
            prompt_version=lead.ai_prompt_version,
            metadata={
                "score": lead.score,
                "confidence": lead.confidence,
                "category": lead.category,
                "scoring_rule_version": lead.scoring_rule_version,
            },
        )

        # Ensure conversation exists & store AI draft (never auto-sent)
        conv_repo = ConversationRepository(self.db)
        convs = conv_repo.get_by_lead_id(lead.workspace_id, lead.id)
        conv = convs[0] if convs else None
        if conv is None:
            conv = Conversation(
                workspace_id=lead.workspace_id,
                lead_id=lead.id,
                source=lead.source,
                status=ConversationStatus.OPEN.value,
                assigned_user_id=lead.owner_id,
                unread_count=1,
            )
            self.db.add(conv)
            self.db.flush()
            self.db.add(
                Message(
                    workspace_id=lead.workspace_id,
                    conversation_id=conv.id,
                    sender_type=MessageSenderType.CUSTOMER.value,
                    sender_name=lead.name,
                    content=lead.requirement,
                    delivery_status="received",
                    is_ai_generated=False,
                )
            )

        suggested_draft = str(final_state.get("suggested_draft", ""))
        if settings_json.get("ai", {}).get("autoDraftResponses", True) and suggested_draft:
            self.db.add(
                Message(
                    workspace_id=lead.workspace_id,
                    conversation_id=conv.id,
                    sender_type=MessageSenderType.AI_DRAFT.value,
                    sender_name="LeadPilot AI Draft",
                    content=suggested_draft,
                    delivery_status="draft",
                    is_ai_generated=True,
                )
            )
            conv.status = ConversationStatus.AI_DRAFT_READY.value
            record_activity(
                self.db,
                workspace_id=lead.workspace_id,
                lead_id=lead.id,
                actor="AI",
                event_type="message_draft_generated",
                event_label="AI Reply Draft Generated",
                description="Draft reply saved to Conversation Inbox for human review.",
                model_name=lead.ai_model_name,
                prompt_version=lead.ai_prompt_version,
            )

        score_result = DeterministicScoreResult(
            score=lead.score,
            category=LeadCategory(lead.category),
            explanation=lead.qualification_reason or "",
            scoring_rule_version=lead.scoring_rule_version,
            human_review_required=bool(final_state.get("human_review_required", False)),
            human_review_reason=final_state.get("human_review_reason"),
            approval_type=final_state.get("approval_type"),
        )
        routed_branch, _ = apply_routing_decision(
            self.db,
            lead=lead,
            score_result=score_result,
            suggested_response=suggested_draft,
            conversation_id=conv.id,
        )

        duration_ms = max(1, int((time.perf_counter() - started) * 1000))
        workflow_execution.execution_status = (
            WorkflowExecutionStatus.AWAITING_HUMAN_REVIEW.value
            if score_result.human_review_required
            else WorkflowExecutionStatus.COMPLETED.value
        )
        workflow_execution.routed_branch = routed_branch
        workflow_execution.duration_ms = duration_ms
        workflow_execution.summary = (
            f"Qualified {lead.name} as {lead.category.upper()} ({lead.score}/100); routed to {routed_branch}."
        )
        workflow_execution.checkpoint_state = {
            "thread_id": f"lead-{lead.id}",
            "final_score": lead.score,
            "final_category": lead.category,
            "routed_branch": routed_branch,
            "validation_errors": final_state.get("validation_errors", []),
        }
        workflow_execution.completed_at = datetime.now(timezone.utc)

        record_activity(
            self.db,
            workspace_id=lead.workspace_id,
            lead_id=lead.id,
            actor="System",
            event_type="workflow_completed",
            event_label="Qualification Workflow Completed",
            description=workflow_execution.summary,
            metadata={"duration_ms": duration_ms, "branch": routed_branch},
        )
        record_audit_log(
            self.db,
            workspace_id=lead.workspace_id,
            actor_id=None,
            actor_label="LangGraph Qualification",
            action="lead_qualified",
            entity_type="lead",
            entity_id=str(lead.id),
            new_value={
                "category": lead.category,
                "score": lead.score,
                "status": lead.status,
                "routed_branch": routed_branch,
            },
        )
        self.db.flush()
        return workflow_execution
