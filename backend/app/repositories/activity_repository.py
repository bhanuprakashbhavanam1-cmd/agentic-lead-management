import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.activity import Activity
from app.models.audit import AuditLog
from app.models.lead import Lead


class ActivityRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_activities(
        self,
        workspace_id: uuid.UUID,
        *,
        lead_id: uuid.UUID | None = None,
        event_type: str | None = None,
        actor: str | None = None,
        search: str | None = None,
        created_after: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Activity], int]:
        stmt = (
            select(Activity)
            .outerjoin(Activity.lead)
            .options(joinedload(Activity.lead))
            .where(Activity.workspace_id == workspace_id)
        )
        if lead_id:
            stmt = stmt.where(Activity.lead_id == lead_id)
        if event_type and event_type != "all":
            stmt = stmt.where(Activity.event_type == event_type)
        if actor and actor != "all":
            stmt = stmt.where(Activity.actor == actor)
        if created_after:
            stmt = stmt.where(Activity.created_at >= created_after)
        if search:
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Activity.event_label.ilike(q),
                    Activity.description.ilike(q),
                    Lead.name.ilike(q),
                    Lead.lead_code.ilike(q),
                )
            )

        total = int(
            self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        )
        stmt = stmt.order_by(Activity.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        return list(self.db.scalars(stmt).unique()), total

    def list_audit_logs(
        self,
        workspace_id: uuid.UUID,
        *,
        entity_type: str | None = None,
        action: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[AuditLog], int]:
        stmt = select(AuditLog).where(AuditLog.workspace_id == workspace_id)
        if entity_type and entity_type != "all":
            stmt = stmt.where(AuditLog.entity_type == entity_type)
        if action and action != "all":
            stmt = stmt.where(AuditLog.action == action)
        total = int(
            self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        )
        stmt = stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        return list(self.db.scalars(stmt)), total
