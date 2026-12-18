import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, UUIDPrimaryKeyMixin, utcnow
from app.domain.enums import WorkflowExecutionStatus


class WorkflowExecution(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "workflow_executions"
    __table_args__ = (
        Index("ix_workflows_workspace_status", "workspace_id", "execution_status"),
        Index("ix_workflows_workspace_started", "workspace_id", "started_at"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_name: Mapped[str] = mapped_column(
        String(120), default="Native Lead Qualification Pipeline", nullable=False
    )
    execution_status: Mapped[str] = mapped_column(
        String(40), default=WorkflowExecutionStatus.QUEUED.value, nullable=False
    )
    routed_branch: Mapped[str | None] = mapped_column(String(48), nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    checkpoint_state: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    lead = relationship("Lead")
