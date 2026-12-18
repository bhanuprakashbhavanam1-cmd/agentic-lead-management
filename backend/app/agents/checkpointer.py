import base64
import threading
from collections.abc import Iterator, Sequence
from datetime import datetime, timezone
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
    get_checkpoint_metadata,
)
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.models.checkpoint import LangGraphCheckpoint, LangGraphCheckpointWrite


class DatabaseCheckpointSaver(BaseCheckpointSaver):
    """
    SQLAlchemy-backed persistent LangGraph checkpointer (Supabase PostgreSQL / SQLite).
    Stores serialized checkpoints and pending writes in `langgraph_checkpoints`
    and `langgraph_checkpoint_writes` so interrupted approval workflows survive restarts.
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        super().__init__()
        self.session_factory = session_factory
        self._lock = threading.RLock()

    def _encode_typed(self, obj: Any) -> tuple[str, str]:
        type_name, raw_bytes = self.serde.dumps_typed(obj)
        return type_name, base64.b64encode(raw_bytes).decode("ascii")

    def _decode_typed(self, type_name: str, encoded: str) -> Any:
        raw_bytes = base64.b64decode(encoded.encode("ascii"))
        return self.serde.loads_typed((type_name, raw_bytes))

    def _row_to_tuple(self, db: Session, row: LangGraphCheckpoint) -> CheckpointTuple:
        checkpoint_obj: Checkpoint = self._decode_typed(row.type_name, row.checkpoint_data)
        meta_blob = row.metadata_json or {}
        if "type" in meta_blob and "data" in meta_blob:
            metadata: CheckpointMetadata = self._decode_typed(meta_blob["type"], meta_blob["data"])
        else:
            metadata = {}

        writes_rows = list(
            db.scalars(
                select(LangGraphCheckpointWrite)
                .where(
                    LangGraphCheckpointWrite.thread_id == row.thread_id,
                    LangGraphCheckpointWrite.checkpoint_ns == row.checkpoint_ns,
                    LangGraphCheckpointWrite.checkpoint_id == row.checkpoint_id,
                )
                .order_by(LangGraphCheckpointWrite.idx.asc())
            )
        )
        pending_writes = [
            (w.task_id, w.channel, self._decode_typed(w.type_name, w.value_data))
            for w in writes_rows
        ]
        parent_config = (
            {
                "configurable": {
                    "thread_id": row.thread_id,
                    "checkpoint_ns": row.checkpoint_ns,
                    "checkpoint_id": row.parent_checkpoint_id,
                }
            }
            if row.parent_checkpoint_id
            else None
        )
        return CheckpointTuple(
            config={
                "configurable": {
                    "thread_id": row.thread_id,
                    "checkpoint_ns": row.checkpoint_ns,
                    "checkpoint_id": row.checkpoint_id,
                }
            },
            checkpoint=checkpoint_obj,
            metadata=metadata,
            parent_config=parent_config,
            pending_writes=pending_writes,
        )

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        configurable = config.get("configurable", {})
        thread_id = str(configurable["thread_id"])
        checkpoint_ns = str(configurable.get("checkpoint_ns", ""))
        checkpoint_id = get_checkpoint_id(config)

        with self._lock, self.session_factory() as db:
            stmt = select(LangGraphCheckpoint).where(
                LangGraphCheckpoint.thread_id == thread_id,
                LangGraphCheckpoint.checkpoint_ns == checkpoint_ns,
            )
            if checkpoint_id:
                stmt = stmt.where(LangGraphCheckpoint.checkpoint_id == checkpoint_id)
            else:
                stmt = stmt.order_by(LangGraphCheckpoint.checkpoint_id.desc()).limit(1)
            row = db.scalar(stmt)
            if row is None:
                return None
            return self._row_to_tuple(db, row)

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        with self._lock, self.session_factory() as db:
            stmt = select(LangGraphCheckpoint)
            if config:
                configurable = config.get("configurable", {})
                if "thread_id" in configurable:
                    stmt = stmt.where(
                        LangGraphCheckpoint.thread_id == str(configurable["thread_id"])
                    )
                if "checkpoint_ns" in configurable:
                    stmt = stmt.where(
                        LangGraphCheckpoint.checkpoint_ns == str(configurable["checkpoint_ns"])
                    )
            if before:
                before_id = get_checkpoint_id(before)
                if before_id:
                    stmt = stmt.where(LangGraphCheckpoint.checkpoint_id < before_id)
            stmt = stmt.order_by(LangGraphCheckpoint.checkpoint_id.desc())
            if limit:
                stmt = stmt.limit(limit)
            rows = list(db.scalars(stmt))
            for row in rows:
                yield self._row_to_tuple(db, row)

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        configurable = config["configurable"]
        thread_id = str(configurable["thread_id"])
        checkpoint_ns = str(configurable.get("checkpoint_ns", ""))
        parent_id = configurable.get("checkpoint_id")
        checkpoint_id = str(checkpoint["id"])

        cp_type, cp_b64 = self._encode_typed(checkpoint)
        meta_obj = get_checkpoint_metadata(config, metadata)
        meta_type, meta_b64 = self._encode_typed(meta_obj)
        now = datetime.now(timezone.utc)

        with self._lock, self.session_factory() as db:
            existing = db.scalar(
                select(LangGraphCheckpoint).where(
                    LangGraphCheckpoint.thread_id == thread_id,
                    LangGraphCheckpoint.checkpoint_ns == checkpoint_ns,
                    LangGraphCheckpoint.checkpoint_id == checkpoint_id,
                )
            )
            if existing:
                existing.type_name = cp_type
                existing.checkpoint_data = cp_b64
                existing.metadata_json = {"type": meta_type, "data": meta_b64}
                existing.updated_at = now
            else:
                db.add(
                    LangGraphCheckpoint(
                        thread_id=thread_id,
                        checkpoint_ns=checkpoint_ns,
                        checkpoint_id=checkpoint_id,
                        parent_checkpoint_id=str(parent_id) if parent_id else None,
                        type_name=cp_type,
                        checkpoint_data=cp_b64,
                        metadata_json={"type": meta_type, "data": meta_b64},
                        created_at=now,
                        updated_at=now,
                    )
                )
            db.commit()

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        configurable = config["configurable"]
        thread_id = str(configurable["thread_id"])
        checkpoint_ns = str(configurable.get("checkpoint_ns", ""))
        checkpoint_id = str(configurable["checkpoint_id"])

        with self._lock, self.session_factory() as db:
            for idx, (channel, value) in enumerate(writes):
                v_type, v_b64 = self._encode_typed(value)
                existing = db.scalar(
                    select(LangGraphCheckpointWrite).where(
                        LangGraphCheckpointWrite.thread_id == thread_id,
                        LangGraphCheckpointWrite.checkpoint_ns == checkpoint_ns,
                        LangGraphCheckpointWrite.checkpoint_id == checkpoint_id,
                        LangGraphCheckpointWrite.task_id == task_id,
                        LangGraphCheckpointWrite.idx == idx,
                    )
                )
                if existing is None:
                    db.add(
                        LangGraphCheckpointWrite(
                            thread_id=thread_id,
                            checkpoint_ns=checkpoint_ns,
                            checkpoint_id=checkpoint_id,
                            task_id=task_id,
                            idx=idx,
                            channel=channel,
                            type_name=v_type,
                            value_data=v_b64,
                            task_path=task_path,
                        )
                    )
            db.commit()

    def delete_thread(self, thread_id: str) -> None:
        with self._lock, self.session_factory() as db:
            db.execute(
                delete(LangGraphCheckpointWrite).where(
                    LangGraphCheckpointWrite.thread_id == thread_id
                )
            )
            db.execute(
                delete(LangGraphCheckpoint).where(LangGraphCheckpoint.thread_id == thread_id)
            )
            db.commit()
