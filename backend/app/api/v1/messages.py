import uuid

from fastapi import APIRouter, Body, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.exceptions import NotFoundException
from app.database.session import get_db
from app.domain.enums import UserRole
from app.models.message import Message
from app.models.user import User
from app.schemas.conversation import MessageOut
from app.schemas.scheduling import EmailApproveAndSendRequest
from app.services.appointment_service import AppointmentService
from app.services.scheduling_workflow_service import SchedulingWorkflowService

router = APIRouter(prefix="/messages", tags=["Messages"])


@router.post("/{message_id}/approve-and-send", response_model=MessageOut)
def approve_and_send_message(
    message_id: uuid.UUID,
    payload: EmailApproveAndSendRequest | None = Body(default=None),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> MessageOut:
    msg = db.scalar(
        select(Message).where(
            Message.id == message_id,
            Message.workspace_id == current_user.workspace_id,
        )
    )
    if msg is None:
        raise NotFoundException("Message", str(message_id))

    svc = AppointmentService(db)
    sent_msg, _ = svc.approve_and_send_email(
        reviewer=current_user,
        message=msg,
        edited_subject=payload.subject if payload else None,
        edited_content=payload.content if payload else None,
        decision_reason=payload.decision_reason if payload else None,
    )
    appt_id_raw = (msg.metadata_json or {}).get("appointment_id")
    if appt_id_raw:
        appt = svc.get_appointment(current_user.workspace_id, uuid.UUID(str(appt_id_raw)))
        SchedulingWorkflowService(db).resume_checkpoint_after_email(appt, sent=True)

    db.commit()
    assert sent_msg is not None
    return MessageOut.model_validate(sent_msg)
