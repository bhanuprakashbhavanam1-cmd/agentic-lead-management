import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.domain.enums import LeadCategory, LeadStatus


class Lead(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "leads"
    __table_args__ = (
        Index("ix_leads_workspace_source", "workspace_id", "source"),
        Index("ix_leads_workspace_category", "workspace_id", "category"),
        Index("ix_leads_workspace_status", "workspace_id", "status"),
        Index("ix_leads_workspace_owner", "workspace_id", "owner_id"),
        Index("ix_leads_workspace_created", "workspace_id", "created_at"),
        Index("ix_leads_source_external_id", "workspace_id", "source", "source_external_id"),
        Index("ix_leads_normalized_email", "workspace_id", "normalized_email"),
        Index("ix_leads_normalized_phone", "workspace_id", "normalized_phone"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lead_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    normalized_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    normalized_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    company: Mapped[str | None] = mapped_column(String(160), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    company_size: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    preferred_channel: Mapped[str] = mapped_column(String(40), default="Email", nullable=False)

    source: Mapped[str] = mapped_column(String(40), nullable=False)
    source_external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    requirement: Mapped[str] = mapped_column(Text, nullable=False)
    budget: Mapped[str | None] = mapped_column(String(120), nullable=True)
    timeline: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decision_maker: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    decision_maker_status: Mapped[str] = mapped_column(
        String(80), default="Unknown", nullable=False
    )

    category: Mapped[str] = mapped_column(
        String(16), default=LeadCategory.WARM.value, nullable=False
    )
    score: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    qualification_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    qualification_signals: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    recommended_action: Mapped[str | None] = mapped_column(String(255), nullable=True)
    scoring_rule_version: Mapped[str] = mapped_column(
        String(40), default="rules-v1.0", nullable=False
    )
    ai_model_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ai_prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)

    status: Mapped[str] = mapped_column(
        String(40), default=LeadStatus.NEW.value, nullable=False
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    human_review_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    opted_out: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    owner = relationship("User", foreign_keys=[owner_id])
    notes: Mapped[list["LeadNote"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan"
    )


class LeadNote(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "lead_notes"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)

    lead: Mapped["Lead"] = relationship(back_populates="notes")
    author = relationship("User")
