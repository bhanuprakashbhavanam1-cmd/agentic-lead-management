import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundException
from app.database.session import get_db
from app.integrations.calendar.adapter import GoogleCalendarAdapter
from app.models.integration import FollowUpTask
from app.models.user import User
from app.repositories.lead_repository import LeadRepository
from app.schemas.activity import FollowUpCreate, FollowUpOut

router = APIRouter(prefix="/followups", tags=["Follow-ups"])


@router.get("", response_model=list[FollowUpOut])
def list_followups(
    status_filter: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FollowUpOut]:
    stmt = (
        select(FollowUpTask)
        .where(FollowUpTask.workspace_id == current_user.workspace_id)
        .order_by(FollowUpTask.due_at.asc())
    )
    if status_filter:
        stmt = stmt.where(FollowUpTask.status == status_filter)
    return [FollowUpOut.model_validate(t) for t in db.scalars(stmt)]


@router.get("/overdue", response_model=list[FollowUpOut])
def list_overdue_followups(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FollowUpOut]:
    now = datetime.now(timezone.utc)
    stmt = (
        select(FollowUpTask)
        .where(
            FollowUpTask.workspace_id == current_user.workspace_id,
            FollowUpTask.status.in_(["Pending", "Overdue"]),
            FollowUpTask.due_at < now,
        )
        .order_by(FollowUpTask.due_at.asc())
    )
    return [FollowUpOut.model_validate(t) for t in db.scalars(stmt)]


@router.post("", response_model=FollowUpOut, status_code=status.HTTP_201_CREATED)
def create_followup(
    payload: FollowUpCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FollowUpOut:
    lead = LeadRepository(db).get_by_id(current_user.workspace_id, payload.lead_id)
    if lead is None:
        raise NotFoundException("Lead", str(payload.lead_id))

    booking_confirmed = False
    external_booking_id = None
    if payload.calendar_provider == "google_calendar":
        res = GoogleCalendarAdapter().schedule_consultation(
            attendee_email=lead.email,
            summary=payload.title,
            start_time=payload.due_at,
        )
        booking_confirmed = res.dispatched
        external_booking_id = res.external_id

    task = FollowUpTask(
        workspace_id=current_user.workspace_id,
        lead_id=lead.id,
        assigned_to_id=payload.assigned_to_id or current_user.id,
        task_type=payload.task_type,
        title=payload.title,
        notes=payload.notes,
        status="Pending",
        calendar_provider=payload.calendar_provider,
        external_booking_id=external_booking_id,
        booking_confirmed=booking_confirmed,
        due_at=payload.due_at,
    )
    db.add(task)
    db.commit()
    return FollowUpOut.model_validate(task)


@router.post("/{task_id}/complete", response_model=FollowUpOut)
def complete_followup(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FollowUpOut:
    task = db.scalar(
        select(FollowUpTask).where(
            FollowUpTask.id == task_id,
            FollowUpTask.workspace_id == current_user.workspace_id,
        )
    )
    if task is None:
        raise NotFoundException("FollowUpTask", str(task_id))
    task.status = "Completed"
    task.completed_at = datetime.now(timezone.utc)
    db.commit()
    return FollowUpOut.model_validate(task)
