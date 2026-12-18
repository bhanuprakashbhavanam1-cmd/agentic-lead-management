import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import NotFoundException
from app.database.session import SessionLocal, get_db
from app.domain.enums import UserRole
from app.models.lead import Lead, LeadNote
from app.models.user import User
from app.models.workflow import WorkflowExecution
from app.repositories.activity_repository import ActivityRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.lead_repository import LeadRepository
from app.schemas.activity import ActivityOut
from app.schemas.common import MessageAck, PaginatedResponse
from app.schemas.conversation import ConversationOut
from app.schemas.lead import (
    LeadAssignRequest,
    LeadCreate,
    LeadCreateResponse,
    LeadNoteCreate,
    LeadNoteOut,
    LeadOut,
    LeadQualifyRequest,
    LeadStatusChangeRequest,
    LeadUpdate,
)
from app.services.conversation_service import serialize_conversation
from app.services.lead_service import LeadService, serialize_lead
from app.services.qualification_service import QualificationService
from app.utils.pagination import build_paginated_result

router = APIRouter(prefix="/leads", tags=["Leads"])


def _run_qualification_bg(lead_id: uuid.UUID, wf_id: uuid.UUID) -> None:
    db = SessionLocal()
    try:
        lead = db.scalar(select(Lead).where(Lead.id == lead_id))
        wf = db.scalar(select(WorkflowExecution).where(WorkflowExecution.id == wf_id))
        if lead:
            QualificationService(db).qualify_lead(lead, workflow_execution=wf)
            db.commit()
    finally:
        db.close()


@router.post("", response_model=LeadCreateResponse, status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadCreateResponse:
    service = LeadService(db)
    lead, wf, duplicates = service.create_lead(
        workspace_id=current_user.workspace_id,
        payload=payload,
        actor=current_user,
    )
    if not payload.run_qualification_async:
        QualificationService(db).qualify_lead(lead, workflow_execution=wf)
    db.commit()

    if payload.run_qualification_async:
        background_tasks.add_task(_run_qualification_bg, lead.id, wf.id)

    refreshed = LeadRepository(db).get_by_id(current_user.workspace_id, lead.id)
    assert refreshed is not None
    return LeadCreateResponse(
        lead=serialize_lead(refreshed),
        workflow_execution_id=wf.id,
        qualification_status=wf.execution_status,
        potential_duplicates=duplicates,
    )


@router.get("", response_model=PaginatedResponse[LeadOut])
def list_leads(
    search: str | None = None,
    source: str | None = None,
    category: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    owner_id: uuid.UUID | None = None,
    days: int | None = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LeadOut]:
    created_after = (
        datetime.now(timezone.utc) - timedelta(days=days) if days and days > 0 else None
    )
    items, total = LeadRepository(db).list_leads(
        current_user.workspace_id,
        viewer_role=current_user.role,
        viewer_id=current_user.id,
        search=search,
        source=source,
        category=category,
        status=status_filter,
        owner_id=owner_id,
        created_after=created_after,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
    serialized = [serialize_lead(item) for item in items]
    paged = build_paginated_result(serialized, total, page, page_size)
    return PaginatedResponse[LeadOut](**paged.model_dump())


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(
    lead_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadOut:
    lead = LeadRepository(db).get_by_id(current_user.workspace_id, lead_id)
    if lead is None:
        raise NotFoundException("Lead", str(lead_id))
    LeadService(db)._assert_access(lead, current_user)
    return serialize_lead(lead)


@router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(
    lead_id: uuid.UUID,
    payload: LeadUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadOut:
    lead = LeadService(db).update_lead(lead_id, payload, current_user)
    db.commit()
    refreshed = LeadRepository(db).get_by_id(current_user.workspace_id, lead.id)
    assert refreshed is not None
    return serialize_lead(refreshed)


@router.delete("/{lead_id}", response_model=MessageAck)
def delete_lead(
    lead_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> MessageAck:
    lead = LeadRepository(db).get_by_id(current_user.workspace_id, lead_id)
    if lead is None:
        raise NotFoundException("Lead", str(lead_id))
    db.delete(lead)
    db.commit()
    return MessageAck(message="Lead deleted", id=lead_id)


@router.post("/{lead_id}/qualify", response_model=LeadOut)
def qualify_lead_endpoint(
    lead_id: uuid.UUID,
    payload: LeadQualifyRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadOut:
    lead = LeadRepository(db).get_by_id(current_user.workspace_id, lead_id)
    if lead is None:
        raise NotFoundException("Lead", str(lead_id))
    LeadService(db)._assert_access(lead, current_user)
    if payload is not None:
        for field in ("requirement", "budget", "timeline", "company", "location"):
            val = getattr(payload, field)
            if val is not None:
                setattr(lead, field, val)
    QualificationService(db).qualify_lead(lead)
    db.commit()
    refreshed = LeadRepository(db).get_by_id(current_user.workspace_id, lead_id)
    assert refreshed is not None
    return serialize_lead(refreshed)


@router.post("/{lead_id}/score", response_model=LeadOut)
def score_lead_endpoint(
    lead_id: uuid.UUID,
    payload: LeadQualifyRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadOut:
    return qualify_lead_endpoint(lead_id, payload, current_user, db)


@router.post("/{lead_id}/assign", response_model=LeadOut)
def assign_lead(
    lead_id: uuid.UUID,
    payload: LeadAssignRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> LeadOut:
    lead = LeadService(db).assign_owner(lead_id, payload.owner_id, current_user)
    db.commit()
    return serialize_lead(lead)


@router.post("/{lead_id}/change-status", response_model=LeadOut)
def change_lead_status(
    lead_id: uuid.UUID,
    payload: LeadStatusChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadOut:
    lead = LeadService(db).change_status(
        lead_id, payload.status, current_user, reason=payload.reason
    )
    db.commit()
    refreshed = LeadRepository(db).get_by_id(current_user.workspace_id, lead.id)
    assert refreshed is not None
    return serialize_lead(refreshed)


@router.get("/{lead_id}/activities", response_model=list[ActivityOut])
def get_lead_activities(
    lead_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ActivityOut]:
    lead = LeadRepository(db).get_by_id(current_user.workspace_id, lead_id)
    if lead is None:
        raise NotFoundException("Lead", str(lead_id))
    LeadService(db)._assert_access(lead, current_user)

    items, _ = ActivityRepository(db).list_activities(
        current_user.workspace_id, lead_id=lead_id, page=1, page_size=100
    )
    return [
        ActivityOut(
            id=a.id,
            workspace_id=a.workspace_id,
            lead_id=a.lead_id,
            lead_code=lead.lead_code,
            customer_name=lead.name,
            customer_email=lead.email,
            user_id=a.user_id,
            actor=a.actor,
            event_type=a.event_type,
            event_label=a.event_label,
            result=a.result,
            description=a.description,
            model_name=a.model_name,
            prompt_version=a.prompt_version,
            metadata_json=a.metadata_json,
            created_at=a.created_at,
        )
        for a in items
    ]


@router.get("/{lead_id}/conversations", response_model=list[ConversationOut])
def get_lead_conversations(
    lead_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    lead = LeadRepository(db).get_by_id(current_user.workspace_id, lead_id)
    if lead is None:
        raise NotFoundException("Lead", str(lead_id))
    LeadService(db)._assert_access(lead, current_user)
    convs = ConversationRepository(db).get_by_lead_id(current_user.workspace_id, lead_id)
    return [serialize_conversation(c) for c in convs]


@router.post("/{lead_id}/notes", response_model=LeadNoteOut, status_code=status.HTTP_201_CREATED)
def add_lead_note(
    lead_id: uuid.UUID,
    payload: LeadNoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadNoteOut:
    note = LeadService(db).add_note(lead_id, payload.content, current_user)
    db.commit()
    return LeadNoteOut(
        id=note.id,
        lead_id=note.lead_id,
        author_id=note.author_id,
        author_name=current_user.full_name,
        content=note.content,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.patch("/{lead_id}/notes/{note_id}", response_model=LeadNoteOut)
def edit_lead_note(
    lead_id: uuid.UUID,
    note_id: uuid.UUID,
    payload: LeadNoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadNoteOut:
    note = db.scalar(
        select(LeadNote).where(
            LeadNote.id == note_id,
            LeadNote.lead_id == lead_id,
            LeadNote.workspace_id == current_user.workspace_id,
        )
    )
    if note is None:
        raise NotFoundException("LeadNote", str(note_id))
    note.content = payload.content
    db.commit()
    return LeadNoteOut(
        id=note.id,
        lead_id=note.lead_id,
        author_id=note.author_id,
        author_name=note.author.full_name if note.author else current_user.full_name,
        content=note.content,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.delete("/{lead_id}/notes/{note_id}", response_model=MessageAck)
def delete_lead_note(
    lead_id: uuid.UUID,
    note_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageAck:
    note = db.scalar(
        select(LeadNote).where(
            LeadNote.id == note_id,
            LeadNote.lead_id == lead_id,
            LeadNote.workspace_id == current_user.workspace_id,
        )
    )
    if note is None:
        raise NotFoundException("LeadNote", str(note_id))
    db.delete(note)
    db.commit()
    return MessageAck(message="Note deleted", id=note_id)
