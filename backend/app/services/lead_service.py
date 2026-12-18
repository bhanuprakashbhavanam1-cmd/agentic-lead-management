import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenException, NotFoundException
from app.domain.enums import LeadStatus, UserRole
from app.domain.policies.status_policy import validate_status_transition
from app.models.conversation import Conversation
from app.models.lead import Lead, LeadNote
from app.models.message import Message
from app.models.user import User
from app.models.workflow import WorkflowExecution
from app.repositories.lead_repository import LeadRepository
from app.repositories.user_repository import UserRepository
from app.schemas.lead import (
    DuplicateMatchOut,
    LeadCreate,
    LeadNoteOut,
    LeadOut,
    LeadUpdate,
)
from app.services.notification_service import (
    enqueue_outbox_event,
    record_activity,
    record_audit_log,
)
from app.utils.validators import normalize_email, normalize_phone


def serialize_lead(lead: Lead) -> LeadOut:
    notes_out = [
        LeadNoteOut(
            id=n.id,
            lead_id=n.lead_id,
            author_id=n.author_id,
            author_name=n.author.full_name if n.author else "Team Member",
            content=n.content,
            created_at=n.created_at,
            updated_at=n.updated_at,
        )
        for n in sorted(lead.notes, key=lambda item: item.created_at, reverse=True)
    ]
    return LeadOut(
        id=lead.id,
        workspace_id=lead.workspace_id,
        lead_code=lead.lead_code,
        name=lead.name,
        email=lead.email,
        phone=lead.phone,
        company=lead.company,
        industry=lead.industry,
        company_size=lead.company_size,
        location=lead.location,
        preferred_channel=lead.preferred_channel,
        source=lead.source,
        source_external_id=lead.source_external_id,
        requirement=lead.requirement,
        budget=lead.budget,
        timeline=lead.timeline,
        decision_maker=lead.decision_maker,
        decision_maker_status=lead.decision_maker_status,
        category=lead.category,
        score=lead.score,
        confidence=lead.confidence,
        qualification_reason=lead.qualification_reason,
        qualification_signals=lead.qualification_signals or {},
        recommended_action=lead.recommended_action,
        scoring_rule_version=lead.scoring_rule_version,
        ai_model_name=lead.ai_model_name,
        ai_prompt_version=lead.ai_prompt_version,
        status=lead.status,
        owner_id=lead.owner_id,
        owner_name=lead.owner.full_name if lead.owner else None,
        human_review_required=lead.human_review_required,
        opted_out=lead.opted_out,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
        notes=notes_out,
    )


class LeadService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = LeadRepository(db)

    def _assert_access(self, lead: Lead, current_user: User) -> None:
        if lead.workspace_id != current_user.workspace_id:
            raise NotFoundException("Lead", str(lead.id))
        if (
            current_user.role == UserRole.SALES_AGENT.value
            and lead.owner_id != current_user.id
        ):
            raise ForbiddenException("Sales Agents can only access leads assigned to them")

    def find_duplicates(
        self,
        workspace_id: uuid.UUID,
        *,
        email: str | None,
        phone: str | None,
        source: str | None,
        source_external_id: str | None,
    ) -> list[DuplicateMatchOut]:
        norm_email = normalize_email(email)
        norm_phone = normalize_phone(phone)
        matches = self.repo.find_potential_duplicates(
            workspace_id,
            normalized_email=norm_email,
            normalized_phone=norm_phone,
            source=source,
            source_external_id=source_external_id,
        )
        results: list[DuplicateMatchOut] = []
        for m in matches:
            reasons = []
            if norm_email and m.normalized_email == norm_email:
                reasons.append("Normalized email match")
            if norm_phone and m.normalized_phone == norm_phone:
                reasons.append("Normalized phone match")
            if source_external_id and m.source_external_id == source_external_id:
                reasons.append("External source ID match")
            results.append(
                DuplicateMatchOut(
                    lead_id=m.id,
                    lead_code=m.lead_code,
                    name=m.name,
                    email=m.email,
                    phone=m.phone,
                    match_reason=", ".join(reasons) or "Attribute match",
                )
            )
        return results

    def create_lead(
        self,
        *,
        workspace_id: uuid.UUID,
        payload: LeadCreate,
        actor: User | None,
        owner_id: uuid.UUID | None = None,
    ) -> tuple[Lead, WorkflowExecution, list[DuplicateMatchOut]]:
        duplicates = self.find_duplicates(
            workspace_id,
            email=str(payload.email) if payload.email else None,
            phone=payload.phone,
            source=payload.source.value,
            source_external_id=payload.source_external_id,
        )

        lead = Lead(
            workspace_id=workspace_id,
            lead_code=self.repo.next_lead_code(workspace_id),
            name=payload.name,
            email=str(payload.email) if payload.email else None,
            normalized_email=normalize_email(str(payload.email) if payload.email else None),
            phone=payload.phone,
            normalized_phone=normalize_phone(payload.phone),
            company=payload.company,
            industry=payload.industry,
            company_size=payload.company_size,
            location=payload.location,
            preferred_channel=payload.preferred_channel,
            source=payload.source.value,
            source_external_id=payload.source_external_id,
            requirement=payload.requirement,
            budget=payload.budget,
            timeline=payload.timeline,
            owner_id=owner_id or (actor.id if actor else None),
            status=LeadStatus.NEW.value,
        )
        self.db.add(lead)
        self.db.flush()

        conv = Conversation(
            workspace_id=workspace_id,
            lead_id=lead.id,
            source=lead.source,
            status="Open",
            assigned_user_id=lead.owner_id,
            unread_count=1,
        )
        self.db.add(conv)
        self.db.flush()
        self.db.add(
            Message(
                workspace_id=workspace_id,
                conversation_id=conv.id,
                sender_type="customer",
                sender_name=lead.name,
                content=lead.requirement,
                delivery_status="received",
                is_ai_generated=False,
            )
        )

        wf = WorkflowExecution(
            workspace_id=workspace_id,
            lead_id=lead.id,
            workflow_name="Native Lead Qualification Pipeline",
            execution_status="Queued",
        )
        self.db.add(wf)
        self.db.flush()

        record_activity(
            self.db,
            workspace_id=workspace_id,
            lead_id=lead.id,
            user_id=actor.id if actor else None,
            actor="Human" if actor else "System",
            event_type="lead_received",
            event_label="Lead Received",
            description=f"Captured inbound {lead.source} inquiry for {lead.name}.",
            metadata={"potential_duplicates": len(duplicates)},
        )
        record_audit_log(
            self.db,
            workspace_id=workspace_id,
            actor_id=actor.id if actor else None,
            actor_label=actor.full_name if actor else "Ingestion API",
            action="lead_created",
            entity_type="lead",
            entity_id=str(lead.id),
            new_value={"lead_code": lead.lead_code, "source": lead.source},
        )
        enqueue_outbox_event(
            self.db,
            workspace_id=workspace_id,
            event_type="lead.created",
            aggregate_id=str(lead.id),
            payload={"lead_id": str(lead.id), "workflow_execution_id": str(wf.id)},
        )
        self.db.flush()
        return lead, wf, duplicates

    def update_lead(
        self, lead_id: uuid.UUID, payload: LeadUpdate, current_user: User
    ) -> Lead:
        lead = self.repo.get_by_id(current_user.workspace_id, lead_id)
        if lead is None:
            raise NotFoundException("Lead", str(lead_id))
        self._assert_access(lead, current_user)

        changes = payload.model_dump(exclude_unset=True)
        prev = {k: getattr(lead, k) for k in changes}
        for field, value in changes.items():
            if field == "email":
                lead.email = str(value) if value else None
                lead.normalized_email = normalize_email(lead.email)
            elif field == "phone":
                lead.phone = value
                lead.normalized_phone = normalize_phone(value)
            else:
                setattr(lead, field, value)

        record_activity(
            self.db,
            workspace_id=lead.workspace_id,
            lead_id=lead.id,
            user_id=current_user.id,
            actor="Human",
            event_type="lead_updated",
            event_label="Lead Profile Updated",
            description=f"{current_user.full_name} updated fields: {', '.join(changes.keys())}.",
        )
        record_audit_log(
            self.db,
            workspace_id=lead.workspace_id,
            actor_id=current_user.id,
            actor_label=current_user.full_name,
            action="lead_updated",
            entity_type="lead",
            entity_id=str(lead.id),
            previous_value=prev,
            new_value=changes,
        )
        self.db.flush()
        return lead

    def assign_owner(
        self, lead_id: uuid.UUID, owner_id: uuid.UUID, current_user: User
    ) -> Lead:
        lead = self.repo.get_by_id(current_user.workspace_id, lead_id)
        if lead is None:
            raise NotFoundException("Lead", str(lead_id))
        self._assert_access(lead, current_user)

        target_owner = UserRepository(self.db).get_by_id(owner_id)
        if target_owner is None or target_owner.workspace_id != current_user.workspace_id:
            raise NotFoundException("User", str(owner_id))

        prev_owner = str(lead.owner_id) if lead.owner_id else None
        lead.owner_id = target_owner.id
        record_activity(
            self.db,
            workspace_id=lead.workspace_id,
            lead_id=lead.id,
            user_id=current_user.id,
            actor="Human",
            event_type="lead_assigned",
            event_label=f"Assigned to {target_owner.full_name}",
            description=f"Ownership transferred to {target_owner.full_name}.",
        )
        record_audit_log(
            self.db,
            workspace_id=lead.workspace_id,
            actor_id=current_user.id,
            actor_label=current_user.full_name,
            action="lead_assigned",
            entity_type="lead",
            entity_id=str(lead.id),
            previous_value={"owner_id": prev_owner},
            new_value={"owner_id": str(target_owner.id)},
        )
        self.db.flush()
        return self.repo.get_by_id(current_user.workspace_id, lead_id)  # type: ignore[return-value]

    def change_status(
        self,
        lead_id: uuid.UUID,
        target_status: LeadStatus,
        current_user: User,
        reason: str | None = None,
    ) -> Lead:
        lead = self.repo.get_by_id(current_user.workspace_id, lead_id)
        if lead is None:
            raise NotFoundException("Lead", str(lead_id))
        self._assert_access(lead, current_user)

        current_status = LeadStatus(lead.status)
        validate_status_transition(current_status, target_status)

        prev_val = lead.status
        lead.status = target_status.value
        record_activity(
            self.db,
            workspace_id=lead.workspace_id,
            lead_id=lead.id,
            user_id=current_user.id,
            actor="Human",
            event_type="status_changed",
            event_label=f"Status Changed to {target_status.value}",
            description=reason or f"Updated status from {prev_val} to {target_status.value}.",
        )
        record_audit_log(
            self.db,
            workspace_id=lead.workspace_id,
            actor_id=current_user.id,
            actor_label=current_user.full_name,
            action="lead_status_changed",
            entity_type="lead",
            entity_id=str(lead.id),
            previous_value={"status": prev_val},
            new_value={"status": target_status.value, "reason": reason},
        )
        self.db.flush()
        return lead

    def add_note(self, lead_id: uuid.UUID, content: str, current_user: User) -> LeadNote:
        lead = self.repo.get_by_id(current_user.workspace_id, lead_id)
        if lead is None:
            raise NotFoundException("Lead", str(lead_id))
        self._assert_access(lead, current_user)

        note = LeadNote(
            workspace_id=lead.workspace_id,
            lead_id=lead.id,
            author_id=current_user.id,
            content=content,
        )
        self.db.add(note)
        self.db.flush()
        return note
