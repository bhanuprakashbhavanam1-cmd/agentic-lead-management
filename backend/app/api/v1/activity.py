from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import ActivityOut, AuditLogOut
from app.schemas.common import PaginatedResponse
from app.utils.pagination import build_paginated_result
from app.utils.validators import mask_email

router = APIRouter(tags=["Activity & Audit"])


@router.get("/activity", response_model=PaginatedResponse[ActivityOut])
def list_activity(
    event_type: str | None = None,
    actor: str | None = None,
    search: str | None = None,
    days: int | None = None,
    mask_pii: bool = True,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ActivityOut]:
    created_after = (
        datetime.now(timezone.utc) - timedelta(days=days) if days and days > 0 else None
    )
    items, total = ActivityRepository(db).list_activities(
        current_user.workspace_id,
        event_type=event_type,
        actor=actor,
        search=search,
        created_after=created_after,
        page=page,
        page_size=page_size,
    )
    serialized = [
        ActivityOut(
            id=a.id,
            workspace_id=a.workspace_id,
            lead_id=a.lead_id,
            lead_code=a.lead.lead_code if a.lead else None,
            customer_name=a.lead.name if a.lead else None,
            customer_email=(
                mask_email(a.lead.email)
                if (mask_pii and a.lead and a.lead.email)
                else (a.lead.email if a.lead else None)
            ),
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
    paged = build_paginated_result(serialized, total, page, page_size)
    return PaginatedResponse[ActivityOut](**paged.model_dump())


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    entity_type: str | None = None,
    action: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogOut]:
    items, total = ActivityRepository(db).list_audit_logs(
        current_user.workspace_id,
        entity_type=entity_type,
        action=action,
        page=page,
        page_size=page_size,
    )
    serialized = [AuditLogOut.model_validate(item) for item in items]
    paged = build_paginated_result(serialized, total, page, page_size)
    return PaginatedResponse[AuditLogOut](**paged.model_dump())
