from sqlalchemy import Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class LangGraphCheckpoint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "langgraph_checkpoints"
    __table_args__ = (
        UniqueConstraint("thread_id", "checkpoint_ns", "checkpoint_id", name="uq_lg_checkpoint_key"),
        Index("ix_lg_checkpoints_thread", "thread_id", "checkpoint_ns"),
    )

    thread_id: Mapped[str] = mapped_column(String(160), nullable=False)
    checkpoint_ns: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    checkpoint_id: Mapped[str] = mapped_column(String(160), nullable=False)
    parent_checkpoint_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    type_name: Mapped[str] = mapped_column(String(120), nullable=False)
    checkpoint_data: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONType, default=dict, nullable=False)


class LangGraphCheckpointWrite(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "langgraph_checkpoint_writes"
    __table_args__ = (
        UniqueConstraint(
            "thread_id",
            "checkpoint_ns",
            "checkpoint_id",
            "task_id",
            "idx",
            name="uq_lg_checkpoint_write_key",
        ),
        Index("ix_lg_writes_lookup", "thread_id", "checkpoint_ns", "checkpoint_id"),
    )

    thread_id: Mapped[str] = mapped_column(String(160), nullable=False)
    checkpoint_ns: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    checkpoint_id: Mapped[str] = mapped_column(String(160), nullable=False)
    task_id: Mapped[str] = mapped_column(String(160), nullable=False)
    idx: Mapped[int] = mapped_column(Integer, nullable=False)
    channel: Mapped[str] = mapped_column(String(160), nullable=False)
    type_name: Mapped[str] = mapped_column(String(120), nullable=False)
    value_data: Mapped[str] = mapped_column(Text, nullable=False)
    task_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)
