import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.agents.graph import get_configured_provider
from app.agents.prompts.qualification_prompts import (
    DRAFT_PROMPT_VERSION,
    DRAFT_SYSTEM_PROMPT,
    build_draft_user_prompt,
    sanitize_draft_signoff,
)
from app.agents.providers.base import AIProviderError, BaseAIProvider
from app.core.exceptions import AppException, ForbiddenException, NotFoundException
from app.domain.enums import (
    ConversationStatus,
    MessageSenderType,
    UserRole,
)
from app.integrations.email.adapter import EmailAdapter
from app.integrations.instagram.adapter import InstagramAdapter
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.conversation import (
    ConversationOut,
    DraftGenerateRequest,
    MessageCreate,
    MessageOut,
)
from app.services.notification_service import (
    enqueue_outbox_event,
    get_workspace_settings,
    record_activity,
    record_audit_log,
    resolve_company_name,
)


def serialize_conversation(conv: Conversation) -> ConversationOut:
    messages_out = [MessageOut.model_validate(m) for m in conv.messages]
    last_msg = messages_out[-1] if messages_out else None
    return ConversationOut(
        id=conv.id,
        workspace_id=conv.workspace_id,
        lead_id=conv.lead_id,
        customer_name=conv.lead.name if conv.lead else "Unknown",
        company=conv.lead.company if conv.lead else None,
        source=conv.source,
        external_conversation_id=conv.external_conversation_id,
        status=conv.status,
        assigned_user_id=conv.assigned_user_id,
        assigned_user_name=conv.assigned_user.full_name if conv.assigned_user else None,
        unread_count=conv.unread_count,
        opted_out=bool(conv.lead.opted_out) if conv.lead else False,
        last_message_preview=last_msg.content[:140] if last_msg else "",
        last_message_at=last_msg.created_at if last_msg else conv.updated_at,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=messages_out,
    )


class ConversationService:
    def __init__(self, db: Session, provider: BaseAIProvider | None = None) -> None:
        self.db = db
        self.repo = ConversationRepository(db)
        self.provider = provider or get_configured_provider()

    def _get_authorized(self, conv_id: uuid.UUID, current_user: User) -> Conversation:
        conv = self.repo.get_by_id(current_user.workspace_id, conv_id)
        if conv is None:
            raise NotFoundException("Conversation", str(conv_id))
        if current_user.role == UserRole.SALES_AGENT.value:
            owner_id = conv.lead.owner_id if conv.lead else None
            if conv.assigned_user_id != current_user.id and owner_id != current_user.id:
                raise ForbiddenException("You do not have access to this conversation")
        return conv

    def send_message(
        self, conv_id: uuid.UUID, payload: MessageCreate, current_user: User
    ) -> Message:
        conv = self._get_authorized(conv_id, current_user)
        if conv.lead and conv.lead.opted_out:
            raise AppException(
                message="Cannot send messages to an opted-out contact",
                status_code=403,
                code="contact_opted_out",
            )

        delivery_status = "sent_internal"
        if payload.dispatch_external:
            if conv.source == "Instagram":
                adapter_res = InstagramAdapter().send_direct_message(
                    conv.lead.source_external_id or "", payload.content
                )
            else:
                adapter_res = EmailAdapter().send_email(
                    conv.lead.email if conv.lead else None,
                    f"Re: {conv.lead.company or 'Your inquiry'}",
                    payload.content,
                )
            delivery_status = "sent" if adapter_res.dispatched else f"pending_config:{adapter_res.status}"

        msg = Message(
            workspace_id=conv.workspace_id,
            conversation_id=conv.id,
            sender_type=MessageSenderType.HUMAN.value,
            sender_name=current_user.full_name,
            content=payload.content,
            delivery_status=delivery_status,
            is_ai_generated=False,
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(msg)
        conv.status = ConversationStatus.WAITING_ON_CUSTOMER.value
        conv.unread_count = 0
        conv.updated_at = datetime.now(timezone.utc)

        record_activity(
            self.db,
            workspace_id=conv.workspace_id,
            lead_id=conv.lead_id,
            user_id=current_user.id,
            actor="Human",
            event_type="message_sent",
            event_label="Outbound Reply Recorded",
            description=f"{current_user.full_name} sent a reply ({delivery_status}).",
        )
        record_audit_log(
            self.db,
            workspace_id=conv.workspace_id,
            actor_id=current_user.id,
            actor_label=current_user.full_name,
            action="message_sent",
            entity_type="conversation",
            entity_id=str(conv.id),
            new_value={"delivery_status": delivery_status, "from_ai_draft": payload.from_ai_draft},
        )
        if payload.dispatch_external:
            enqueue_outbox_event(
                self.db,
                workspace_id=conv.workspace_id,
                event_type="message.dispatch_requested",
                aggregate_id=str(conv.id),
                payload={"conversation_id": str(conv.id), "message_id": str(msg.id)},
            )
        self.db.flush()
        return msg

    def generate_ai_draft(
        self,
        conv_id: uuid.UUID,
        current_user: User,
        overrides: DraftGenerateRequest | None = None,
    ) -> Message:
        conv = self._get_authorized(conv_id, current_user)
        if conv.lead and conv.lead.opted_out:
            raise AppException(
                message="Cannot draft automated replies for an opted-out contact",
                status_code=403,
                code="contact_opted_out",
            )

        lead = conv.lead
        recent = [m.content for m in conv.messages[-5:]]
        if overrides and overrides.recent_message:
            recent = [*recent, overrides.recent_message]
        first_name = (lead.name.split(" ")[0] if lead else "there")
        settings_json = get_workspace_settings(self.db, conv.workspace_id)
        sender_company = (
            (overrides.sender_company if overrides else None)
            or resolve_company_name(self.db, conv.workspace_id, settings_json)
        )
        sender_name = (
            (overrides.sender_name if overrides else None)
            or current_user.full_name
            or (conv.assigned_user.full_name if conv.assigned_user else None)
        )
        effective_requirement = (
            (overrides.requirement if overrides else None)
            or (lead.requirement if lead else "")
        )
        effective_timeline = (
            (overrides.timeline if overrides else None)
            or (lead.timeline if lead else None)
        )
        draft_text = (
            f"Hi {first_name}, thanks for your patience! Regarding {effective_requirement or 'your inquiry'}, "
            "we'd love to schedule a brief scoping call to confirm timeline and architecture."
        )
        model_used = "fallback-template"

        if self.provider.is_configured:
            try:
                user_prompt = build_draft_user_prompt(
                    customer_name=lead.name if lead else "Customer",
                    company=lead.company if lead else None,
                    category=lead.category if lead else "warm",
                    requirement=effective_requirement,
                    timeline=effective_timeline,
                    recent_messages=recent,
                    sender_name=sender_name,
                    sender_company=sender_company,
                )
                generated = self.provider.generate_text(DRAFT_SYSTEM_PROMPT, user_prompt)
                if generated:
                    draft_text = sanitize_draft_signoff(
                        generated,
                        sender_name=sender_name,
                        sender_company=sender_company,
                    )
                    model_used = f"{self.provider.provider_name}:{self.provider.model_name}"
            except AIProviderError:
                pass

        draft_msg = Message(
            workspace_id=conv.workspace_id,
            conversation_id=conv.id,
            sender_type=MessageSenderType.AI_DRAFT.value,
            sender_name="LeadPilot AI Draft",
            content=draft_text,
            delivery_status="draft",
            is_ai_generated=True,
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(draft_msg)
        conv.status = ConversationStatus.AI_DRAFT_READY.value
        conv.updated_at = datetime.now(timezone.utc)

        record_activity(
            self.db,
            workspace_id=conv.workspace_id,
            lead_id=conv.lead_id,
            user_id=current_user.id,
            actor="AI",
            event_type="message_draft_generated",
            event_label="AI Reply Draft Generated",
            description="Generated draft reply awaiting human send.",
            model_name=model_used,
            prompt_version=DRAFT_PROMPT_VERSION,
        )
        self.db.flush()
        return draft_msg

    def assign(
        self, conv_id: uuid.UUID, user_id: uuid.UUID, current_user: User
    ) -> Conversation:
        conv = self._get_authorized(conv_id, current_user)
        target = UserRepository(self.db).get_by_id(user_id)
        if target is None or target.workspace_id != current_user.workspace_id:
            raise NotFoundException("User", str(user_id))
        conv.assigned_user_id = target.id
        self.db.flush()
        return self.repo.get_by_id(current_user.workspace_id, conv_id)  # type: ignore[return-value]

    def update_status(
        self, conv_id: uuid.UUID, status_val: ConversationStatus, current_user: User
    ) -> Conversation:
        conv = self._get_authorized(conv_id, current_user)
        conv.status = status_val.value
        if status_val == ConversationStatus.RESOLVED:
            conv.unread_count = 0
        self.db.flush()
        return conv
