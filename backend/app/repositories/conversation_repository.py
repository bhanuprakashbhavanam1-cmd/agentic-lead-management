import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.domain.enums import UserRole
from app.models.conversation import Conversation
from app.models.lead import Lead


class ConversationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(
        self, workspace_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Conversation | None:
        return self.db.scalar(
            select(Conversation)
            .options(
                joinedload(Conversation.lead),
                joinedload(Conversation.assigned_user),
                joinedload(Conversation.messages),
            )
            .where(
                Conversation.workspace_id == workspace_id,
                Conversation.id == conversation_id,
            )
        )

    def get_by_lead_id(
        self, workspace_id: uuid.UUID, lead_id: uuid.UUID
    ) -> list[Conversation]:
        return list(
            self.db.scalars(
                select(Conversation)
                .options(
                    joinedload(Conversation.lead),
                    joinedload(Conversation.assigned_user),
                    joinedload(Conversation.messages),
                )
                .where(
                    Conversation.workspace_id == workspace_id,
                    Conversation.lead_id == lead_id,
                )
            ).unique()
        )

    def get_by_external_id(
        self, workspace_id: uuid.UUID, source: str, external_conversation_id: str
    ) -> Conversation | None:
        return self.db.scalar(
            select(Conversation).where(
                Conversation.workspace_id == workspace_id,
                Conversation.source == source,
                Conversation.external_conversation_id == external_conversation_id,
            )
        )

    def list_conversations(
        self,
        workspace_id: uuid.UUID,
        *,
        viewer_role: str,
        viewer_id: uuid.UUID,
        source: str | None = None,
        unread_only: bool = False,
        assigned_to_me: bool = False,
    ) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .join(Conversation.lead)
            .options(
                joinedload(Conversation.lead),
                joinedload(Conversation.assigned_user),
                joinedload(Conversation.messages),
            )
            .where(Conversation.workspace_id == workspace_id)
        )
        if viewer_role == UserRole.SALES_AGENT.value:
            stmt = stmt.where(
                (Conversation.assigned_user_id == viewer_id) | (Lead.owner_id == viewer_id)
            )
        if source and source != "all":
            stmt = stmt.where(Conversation.source == source)
        if unread_only:
            stmt = stmt.where(Conversation.unread_count > 0)
        if assigned_to_me:
            stmt = stmt.where(Conversation.assigned_user_id == viewer_id)

        stmt = stmt.order_by(Conversation.updated_at.desc())
        return list(self.db.scalars(stmt).unique())
