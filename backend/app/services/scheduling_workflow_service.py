import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.agents.checkpointer import DatabaseCheckpointSaver
from app.agents.graph import get_configured_provider
from app.agents.prompts.scheduling_prompts import SCHEDULING_EXTRACTION_PROMPT_VERSION
from app.agents.providers.base import BaseAIProvider
from app.agents.scheduling_graph import build_scheduling_graph
from app.database.session import SessionLocal
from app.domain.enums import (
    AppointmentStatus,
    ApprovalStatus,
    ApprovalType,
    ConversationStatus,
    MessageSenderType,
    NotificationType,
)
from app.models.appointment import Appointment
from app.models.approval import Approval
from app.models.conversation import Conversation
from app.models.lead import Lead
from app.models.message import Message
from app.models.user import User
from app.services.appointment_service import AppointmentService
from app.services.google_calendar_service import GoogleCalendarService
from app.services.notification_service import (
    create_notification,
    get_workspace_settings,
    record_activity,
    resolve_company_name,
)


class SchedulingWorkflowService:
    def __init__(
        self,
        db: Session,
        *,
        provider: BaseAIProvider | None = None,
        calendar_service: GoogleCalendarService | None = None,
        checkpointer: DatabaseCheckpointSaver | None = None,
    ) -> None:
        self.db = db
        self.provider = provider or get_configured_provider()
        self.calendar_service = calendar_service or GoogleCalendarService(db)
        self.appt_service = AppointmentService(db, calendar_service=self.calendar_service)
        if checkpointer is not None:
            self.checkpointer = checkpointer
        else:
            bound_factory = sessionmaker(
                bind=db.get_bind(),
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
                class_=Session,
            )
            self.checkpointer = DatabaseCheckpointSaver(bound_factory)

    def _find_active_appointment(
        self, workspace_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Appointment | None:
        active_statuses = [
            AppointmentStatus.REQUESTED.value,
            AppointmentStatus.NEEDS_CLARIFICATION.value,
            AppointmentStatus.CHECKING_AVAILABILITY.value,
            AppointmentStatus.AWAITING_SLOT_SELECTION.value,
            AppointmentStatus.AWAITING_BOOKING_APPROVAL.value,
            AppointmentStatus.RESCHEDULE_REQUESTED.value,
        ]
        return self.db.scalar(
            select(Appointment)
            .where(
                Appointment.workspace_id == workspace_id,
                Appointment.conversation_id == conversation_id,
                Appointment.status.in_(active_statuses),
            )
            .order_by(Appointment.created_at.desc())
            .limit(1)
        )

    def _find_latest_booked_appointment(
        self, workspace_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Appointment | None:
        return self.db.scalar(
            select(Appointment)
            .where(
                Appointment.workspace_id == workspace_id,
                Appointment.conversation_id == conversation_id,
                Appointment.status == AppointmentStatus.BOOKED.value,
            )
            .order_by(Appointment.created_at.desc())
            .limit(1)
        )

    def process_customer_message(
        self,
        *,
        conversation: Conversation,
        message_text: str,
        actor: User | None = None,
        sender_email: str | None = None,
    ) -> dict[str, Any]:
        lead = conversation.lead or self.db.scalar(
            select(Lead).where(Lead.id == conversation.lead_id)
        )
        if lead is None:
            return {"triggered": False, "reason": "lead_not_found"}

        ws_settings = get_workspace_settings(self.db, conversation.workspace_id)
        sched = ws_settings.get("scheduling", {})
        sender_company = resolve_company_name(self.db, conversation.workspace_id, ws_settings)
        sender_name = (
            conversation.assigned_user.full_name
            if getattr(conversation, "assigned_user", None)
            else (lead.owner.full_name if getattr(lead, "owner", None) else None)
        )

        # Build recent context from saved messages
        recent = [m.content for m in conversation.messages[-5:]]
        graph = build_scheduling_graph(
            self.provider,
            checkpointer=self.checkpointer,
        )
        thread_id = f"sched-conv-{conversation.id}"
        # Start fresh extraction pass on a versioned thread if previous pass ended, or unique per message
        run_thread_id = f"{thread_id}-{hashlib.sha256(message_text.encode('utf-8')).hexdigest()[:10]}"
        config = {"configurable": {"thread_id": run_thread_id}}

        existing_active = self._find_active_appointment(
            conversation.workspace_id, conversation.id
        )
        initial_state = {
            "workspace_id": str(conversation.workspace_id),
            "lead_id": str(lead.id),
            "conversation_id": str(conversation.id),
            "customer_name": lead.name,
            "company": lead.company,
            "customer_email": sender_email or lead.email,
            "lead_requirement": lead.requirement,
            "recent_messages": recent,
            "latest_message": message_text,
            "sender_name": sender_name,
            "sender_company": sender_company,
            "configured_timezone": sched.get("workspaceTimezone"),
            "configured_duration_minutes": sched.get("defaultDurationMinutes"),
            "auto_send_clarification": bool(sched.get("autoSendClarification", False)),
            "has_active_appointment": existing_active is not None,
            "scheduling_rules": sched,
        }
        state = graph.invoke(initial_state, config=config)
        intent = state.get("intent", "unrelated")

        if intent in {"general_question", "unrelated"}:
            return {"triggered": False, "intent": intent}

        extracted = state.get("extracted") or {}

        # Cancellation workflow
        if intent == "cancel_meeting":
            booked = self._find_latest_booked_appointment(conversation.workspace_id, conversation.id)
            if booked is None:
                return {"triggered": True, "intent": intent, "status": "no_booked_appointment"}
            # Create human review approval for cancellation if policy requires, or cancel safely with audit
            appr = Approval(
                workspace_id=conversation.workspace_id,
                lead_id=lead.id,
                conversation_id=conversation.id,
                approval_type=ApprovalType.ACTION_APPROVAL.value,
                reason=f"Customer requested to cancel meeting '{booked.title}'",
                original_message=message_text,
                ai_analysis="Detected meeting cancellation request in customer reply.",
                ai_recommendation="Confirm cancellation of Google Calendar event and send acknowledgement.",
                suggested_response=(
                    f"Hi {lead.name.split(' ')[0]}, we've cancelled your meeting as requested. "
                    "Please let us know whenever you'd like to reconnect."
                ),
                confidence=float(extracted.get("confidence", 0.85)),
                status=ApprovalStatus.PENDING.value,
                assigned_to_id=lead.owner_id,
                metadata_json={"appointment_id": str(booked.id), "action": "cancel"},
                created_at=datetime.now(timezone.utc),
            )
            self.db.add(appr)
            create_notification(
                self.db,
                workspace_id=conversation.workspace_id,
                notification_type=NotificationType.APPOINTMENT_CANCELLED.value,
                title=f"Cancellation Requested: {lead.name}",
                description=f"Review cancellation request for '{booked.title}'.",
                related_lead_id=lead.id,
                related_conversation_id=conversation.id,
                related_appointment_id=booked.id,
                related_approval_id=appr.id,
            )
            self.db.flush()
            return {"triggered": True, "intent": intent, "approval_id": str(appr.id)}

        # Reschedule workflow: keep existing booked meeting intact until new slot is booked
        if intent == "reschedule_meeting":
            booked = self._find_latest_booked_appointment(conversation.workspace_id, conversation.id)
            if booked is not None and not state.get("requires_clarification"):
                appt, appr, err = self.appt_service.initiate_reschedule(
                    booked,
                    preferred_date=extracted.get("preferred_date"),
                    date_expression=extracted.get("date_expression"),
                    start_hhmm=extracted.get("preferred_start_time"),
                    end_hhmm=extracted.get("preferred_end_time"),
                    timezone_name=extracted.get("timezone") or sched.get("workspaceTimezone"),
                    duration_minutes=extracted.get("meeting_duration_minutes") or sched.get("defaultDurationMinutes"),
                    reason=message_text,
                    actor=actor,
                )
                return {
                    "triggered": True,
                    "intent": intent,
                    "appointment_id": str(appt.id),
                    "approval_id": str(appr.id) if appr else None,
                    "error": err,
                }

        record_activity(
            self.db,
            workspace_id=conversation.workspace_id,
            lead_id=lead.id,
            actor="AI",
            event_type="scheduling_intent_detected",
            event_label="LeadPilot AI identified a meeting scheduling request.",
            description=extracted.get("explanation") or "Extracted scheduling intent from customer reply.",
            model_name=f"{self.provider.provider_name}:{self.provider.model_name}",
            prompt_version=SCHEDULING_EXTRACTION_PROMPT_VERSION,
            metadata={"intent": intent, "extracted": extracted},
        )
        create_notification(
            self.db,
            workspace_id=conversation.workspace_id,
            notification_type=NotificationType.AVAILABILITY_RECEIVED.value,
            title=f"Scheduling Availability Received: {lead.name}",
            description=message_text[:200],
            related_lead_id=lead.id,
            related_conversation_id=conversation.id,
        )

        # Update existing pending appointment instead of duplicating if customer updates availability
        appt = self._find_active_appointment(conversation.workspace_id, conversation.id)
        eff_tz = extracted.get("timezone") or sched.get("workspaceTimezone") or (appt.timezone if appt else "UTC")
        eff_dur = (
            extracted.get("meeting_duration_minutes")
            or sched.get("defaultDurationMinutes")
            or (appt.duration_minutes if appt else 30)
        )
        title = extracted.get("meeting_purpose") or (appt.title if appt else f"Consultation – {lead.company or lead.name}")

        if appt is None:
            appt = Appointment(
                workspace_id=conversation.workspace_id,
                lead_id=lead.id,
                conversation_id=conversation.id,
                title=str(title)[:240],
                description=message_text,
                customer_email=extracted.get("customer_email") or sender_email or lead.email,
                timezone=eff_tz,
                duration_minutes=int(eff_dur),
                requested_date=extracted.get("preferred_date"),
                date_expression=extracted.get("date_expression"),
                requested_start_time=extracted.get("preferred_start_time"),
                requested_end_time=extracted.get("preferred_end_time"),
                extraction_confidence=float(extracted.get("confidence", 0.75)),
                ai_explanation=extracted.get("explanation"),
                extracted_payload={**extracted, "langgraph_thread_id": run_thread_id},
                status=AppointmentStatus.REQUESTED.value,
                created_by=actor.id if actor else None,
            )
            self.db.add(appt)
            self.db.flush()
        else:
            appt.description = message_text
            appt.customer_email = extracted.get("customer_email") or sender_email or appt.customer_email or lead.email
            if extracted.get("timezone") or sched.get("workspaceTimezone"):
                appt.timezone = extracted.get("timezone") or sched.get("workspaceTimezone")
            if extracted.get("meeting_duration_minutes") or sched.get("defaultDurationMinutes"):
                appt.duration_minutes = int(extracted.get("meeting_duration_minutes") or sched.get("defaultDurationMinutes"))
            if extracted.get("preferred_date"):
                appt.requested_date = extracted["preferred_date"]
            if extracted.get("date_expression"):
                appt.date_expression = extracted["date_expression"]
            if extracted.get("preferred_start_time"):
                appt.requested_start_time = extracted["preferred_start_time"]
            if extracted.get("preferred_end_time"):
                appt.requested_end_time = extracted["preferred_end_time"]
            appt.extraction_confidence = float(extracted.get("confidence", appt.extraction_confidence))
            appt.ai_explanation = extracted.get("explanation") or appt.ai_explanation
            appt.extracted_payload = {**extracted, "langgraph_thread_id": run_thread_id}
            self.db.flush()

        # Clarification branch when mandatory scheduling details are missing or ambiguous
        if state.get("requires_clarification"):
            appt.status = AppointmentStatus.NEEDS_CLARIFICATION.value
            clarification_text = state.get("clarification_draft") or ""
            draft_msg = Message(
                workspace_id=conversation.workspace_id,
                conversation_id=conversation.id,
                sender_type=MessageSenderType.AI_DRAFT.value,
                sender_name="LeadPilot AI Draft",
                content=clarification_text,
                message_type="clarification_draft",
                delivery_status="draft",
                is_ai_generated=True,
                metadata_json={
                    "appointment_id": str(appt.id),
                    "missing_fields": state.get("missing_fields", []),
                },
                created_at=datetime.now(timezone.utc),
            )
            self.db.add(draft_msg)
            conversation.status = ConversationStatus.AI_DRAFT_READY.value
            conversation.updated_at = datetime.now(timezone.utc)

            create_notification(
                self.db,
                workspace_id=conversation.workspace_id,
                notification_type=NotificationType.CLARIFICATION_REQUIRED.value,
                title=f"Scheduling Clarification Needed: {lead.name}",
                description=f"Missing: {', '.join(state.get('missing_fields', []))}. Draft saved for review.",
                related_lead_id=lead.id,
                related_conversation_id=conversation.id,
                related_appointment_id=appt.id,
            )
            self.db.flush()
            return {
                "triggered": True,
                "intent": intent,
                "status": AppointmentStatus.NEEDS_CLARIFICATION.value,
                "appointment_id": str(appt.id),
                "missing_fields": state.get("missing_fields", []),
                "clarification_draft": clarification_text,
                "draft_message_id": str(draft_msg.id),
            }

        # Complete scheduling info -> check Google Calendar FreeBusy and create Booking Approval
        appt, approval, err = self.appt_service.search_and_propose_slots(
            appt,
            preferred_date=extracted.get("preferred_date"),
            date_expression=extracted.get("date_expression"),
            start_hhmm=extracted.get("preferred_start_time"),
            end_hhmm=extracted.get("preferred_end_time"),
            timezone_name=extracted.get("timezone") or sched.get("workspaceTimezone"),
            duration_minutes=extracted.get("meeting_duration_minutes") or sched.get("defaultDurationMinutes"),
            actor=actor,
        )
        return {
            "triggered": True,
            "intent": intent,
            "status": appt.status,
            "appointment_id": str(appt.id),
            "approval_id": str(approval.id) if approval else None,
            "slots_count": len(appt.slots),
            "error": err,
        }

    def resume_checkpoint_after_booking(self, appointment: Appointment) -> None:
        thread_id = (appointment.extracted_payload or {}).get("langgraph_thread_id")
        if not thread_id:
            return
        try:
            graph = build_scheduling_graph(
                self.provider,
                checkpointer=self.checkpointer,
            )
            graph.invoke(
                Command(
                    resume={
                        "approved": appointment.status == AppointmentStatus.BOOKED.value,
                        "calendar_event_id": appointment.calendar_event_id,
                        "meeting_url": appointment.meeting_url,
                        "email_approval_id": str(appointment.email_approval_id)
                        if appointment.email_approval_id
                        else None,
                    }
                ),
                config={"configurable": {"thread_id": thread_id}},
            )
        except Exception:
            # Checkpoint may already be completed or started outside graph; never fail a committed booking
            pass

    def resume_checkpoint_after_email(self, appointment: Appointment, *, sent: bool) -> None:
        thread_id = (appointment.extracted_payload or {}).get("langgraph_thread_id")
        if not thread_id:
            return
        try:
            graph = build_scheduling_graph(
                self.provider,
                checkpointer=self.checkpointer,
            )
            graph.invoke(
                Command(resume={"approved": sent, "sent": sent}),
                config={"configurable": {"thread_id": thread_id}},
            )
        except Exception:
            pass
