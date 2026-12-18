from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.domain.enums import UserRole
from app.models.message import Message
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository
from app.schemas.common import MessageAck
from app.schemas.conversation import (
    ConversationAssignRequest,
    ConversationOut,
    ConversationStatusRequest,
    DraftGenerateRequest,
    MessageCreate,
    MessageOut,
)
from app.schemas.scheduling import CustomerReplyInput
from app.services.conversation_service import (
    ConversationService,
    serialize_conversation,
)
from app.services.scheduling_workflow_service import SchedulingWorkflowService

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    source: str | None = None,
    unread_only: bool = False,
    assigned_to_me: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    convs = ConversationRepository(db).list_conversations(
        current_user.workspace_id,
        viewer_role=current_user.role,
        viewer_id=current_user.id,
        source=source,
        unread_only=unread_only,
        assigned_to_me=assigned_to_me,
    )
    return [serialize_conversation(c) for c in convs]


@router.get("/{conversation_id}", response_model=ConversationOut)
def get_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationOut:
    conv = ConversationService(db)._get_authorized(conversation_id, current_user)
    return serialize_conversation(conv)


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
def get_messages(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MessageOut]:
    conv = ConversationService(db)._get_authorized(conversation_id, current_user)
    return [MessageOut.model_validate(m) for m in conv.messages]


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
)
def send_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageOut:
    msg = ConversationService(db).send_message(conversation_id, payload, current_user)
    db.commit()
    return MessageOut.model_validate(msg)


@router.post(
    "/{conversation_id}/draft",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_draft(
    conversation_id: uuid.UUID,
    payload: DraftGenerateRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageOut:
    msg = ConversationService(db).generate_ai_draft(
        conversation_id, current_user, overrides=payload
    )
    db.commit()
    return MessageOut.model_validate(msg)


@router.post(
    "/{conversation_id}/messages/draft",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_message_draft_alias(
    conversation_id: uuid.UUID,
    payload: DraftGenerateRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageOut:
    return generate_draft(conversation_id, payload, current_user, db)


@router.post(
    "/{conversation_id}/customer-reply",
    status_code=status.HTTP_201_CREATED,
)
def record_customer_reply(
    conversation_id: uuid.UUID,
    payload: CustomerReplyInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    conv = ConversationService(db)._get_authorized(conversation_id, current_user)
    now = datetime.now(timezone.utc)
    msg = Message(
        workspace_id=conv.workspace_id,
        conversation_id=conv.id,
        sender_type="customer",
        sender_name=payload.sender_name or (conv.lead.name if conv.lead else "Customer"),
        content=payload.content,
        delivery_status="received",
        is_ai_generated=False,
        created_at=now,
    )
    db.add(msg)
    conv.unread_count += 1
    conv.updated_at = now
    db.flush()

    scheduling = SchedulingWorkflowService(db).process_customer_message(
        conversation=conv,
        message_text=payload.content,
        actor=current_user,
        sender_email=str(payload.sender_email) if payload.sender_email else None,
    )
    db.commit()
    return {
        "message": MessageOut.model_validate(msg).model_dump(mode="json"),
        "scheduling": scheduling,
    }


@router.post("/{conversation_id}/read", response_model=MessageAck)
def mark_read(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageAck:
    conv = ConversationService(db)._get_authorized(conversation_id, current_user)
    conv.unread_count = 0
    db.commit()
    return MessageAck(message="Conversation marked read", id=conversation_id)


@router.patch("/{conversation_id}/assign", response_model=ConversationOut)
def assign_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationAssignRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> ConversationOut:
    conv = ConversationService(db).assign(
        conversation_id, payload.assigned_user_id, current_user
    )
    db.commit()
    return serialize_conversation(conv)


@router.patch("/{conversation_id}/status", response_model=ConversationOut)
def update_conversation_status(
    conversation_id: uuid.UUID,
    payload: ConversationStatusRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationOut:
    conv = ConversationService(db).update_status(
        conversation_id, payload.status, current_user
    )
    db.commit()
    refreshed = ConversationService(db)._get_authorized(conversation_id, current_user)
    return serialize_conversation(refreshed)
