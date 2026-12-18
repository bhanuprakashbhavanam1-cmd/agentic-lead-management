import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.domain.enums import UserRole
from app.models.lead import Lead, LeadNote


class LeadRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def next_lead_code(self, workspace_id: uuid.UUID) -> str:
        count = int(
            self.db.scalar(
                select(func.count()).select_from(Lead).where(Lead.workspace_id == workspace_id)
            )
            or 0
        )
        return f"LD-{1001 + count}"

    def get_by_id(
        self, workspace_id: uuid.UUID, lead_id: uuid.UUID
    ) -> Lead | None:
        return self.db.scalar(
            select(Lead)
            .options(joinedload(Lead.owner), joinedload(Lead.notes).joinedload(LeadNote.author))
            .where(Lead.workspace_id == workspace_id, Lead.id == lead_id)
        )

    def find_potential_duplicates(
        self,
        workspace_id: uuid.UUID,
        normalized_email: str | None = None,
        normalized_phone: str | None = None,
        source: str | None = None,
        source_external_id: str | None = None,
    ) -> list[Lead]:
        conditions = []
        if normalized_email:
            conditions.append(Lead.normalized_email == normalized_email)
        if normalized_phone:
            conditions.append(Lead.normalized_phone == normalized_phone)
        if source and source_external_id:
            conditions.append(
                (Lead.source == source) & (Lead.source_external_id == source_external_id)
            )
        if not conditions:
            return []
        return list(
            self.db.scalars(
                select(Lead)
                .where(Lead.workspace_id == workspace_id, or_(*conditions))
                .order_by(Lead.created_at.desc())
            )
        )

    def list_leads(
        self,
        workspace_id: uuid.UUID,
        *,
        viewer_role: str,
        viewer_id: uuid.UUID,
        search: str | None = None,
        source: str | None = None,
        category: str | None = None,
        status: str | None = None,
        owner_id: uuid.UUID | None = None,
        created_after: datetime | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Lead], int]:
        stmt = (
            select(Lead)
            .options(joinedload(Lead.owner))
            .where(Lead.workspace_id == workspace_id)
        )

        if viewer_role == UserRole.SALES_AGENT.value:
            stmt = stmt.where(Lead.owner_id == viewer_id)

        if search:
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Lead.name.ilike(q),
                    Lead.email.ilike(q),
                    Lead.company.ilike(q),
                    Lead.requirement.ilike(q),
                    Lead.lead_code.ilike(q),
                )
            )
        if source and source != "all":
            stmt = stmt.where(Lead.source == source)
        if category and category != "all":
            stmt = stmt.where(Lead.category == category)
        if status and status != "all":
            stmt = stmt.where(Lead.status == status)
        if owner_id:
            stmt = stmt.where(Lead.owner_id == owner_id)
        if created_after:
            stmt = stmt.where(Lead.created_at >= created_after)

        count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
        total = int(self.db.scalar(count_stmt) or 0)

        sort_column = {
            "score": Lead.score,
            "confidence": Lead.confidence,
            "name": Lead.name,
            "category": Lead.category,
            "created_at": Lead.created_at,
        }.get(sort_by, Lead.created_at)

        stmt = stmt.order_by(
            sort_column.asc() if sort_dir == "asc" else sort_column.desc()
        )
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        items = list(self.db.scalars(stmt).unique())
        return items, total
