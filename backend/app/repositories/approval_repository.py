import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.approval import Approval


class ApprovalRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(
        self, workspace_id: uuid.UUID, approval_id: uuid.UUID
    ) -> Approval | None:
        return self.db.scalar(
            select(Approval)
            .options(
                joinedload(Approval.lead),
                joinedload(Approval.assigned_to),
                joinedload(Approval.reviewer),
            )
            .where(Approval.workspace_id == workspace_id, Approval.id == approval_id)
        )

    def list_approvals(
        self,
        workspace_id: uuid.UUID,
        *,
        status: str | None = None,
        approval_type: str | None = None,
    ) -> list[Approval]:
        stmt = (
            select(Approval)
            .options(
                joinedload(Approval.lead),
                joinedload(Approval.assigned_to),
                joinedload(Approval.reviewer),
            )
            .where(Approval.workspace_id == workspace_id)
        )
        if status and status != "all":
            stmt = stmt.where(Approval.status == status)
        if approval_type and approval_type != "all":
            stmt = stmt.where(Approval.approval_type == approval_type)

        stmt = stmt.order_by(Approval.created_at.desc())
        return list(self.db.scalars(stmt).unique())
