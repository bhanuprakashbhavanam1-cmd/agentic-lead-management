import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import RefreshToken, User, Workspace


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def count_users(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(User)) or 0)

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id))

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower().strip()))

    def list_by_workspace(self, workspace_id: uuid.UUID) -> list[User]:
        return list(
            self.db.scalars(
                select(User)
                .where(User.workspace_id == workspace_id)
                .order_by(User.created_at.asc())
            )
        )

    def get_default_workspace(self) -> Workspace | None:
        return self.db.scalar(select(Workspace).order_by(Workspace.created_at.asc()))

    def create_workspace(self, name: str, slug: str) -> Workspace:
        ws = Workspace(name=name, slug=slug)
        self.db.add(ws)
        self.db.flush()
        return ws

    def create_user(
        self,
        workspace_id: uuid.UUID,
        full_name: str,
        email: str,
        password_hash: str,
        role: str,
        avatar_color: str = "#7167F8",
    ) -> User:
        user = User(
            workspace_id=workspace_id,
            full_name=full_name,
            email=email.lower().strip(),
            password_hash=password_hash,
            role=role,
            avatar_color=avatar_color,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def save_refresh_token(self, token: RefreshToken) -> RefreshToken:
        self.db.add(token)
        self.db.flush()
        return token

    def get_refresh_token_by_hash(self, token_hash: str) -> RefreshToken | None:
        return self.db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )

    def revoke_user_refresh_tokens(self, user_id: uuid.UUID) -> None:
        tokens = self.db.scalars(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.is_revoked.is_(False),
            )
        )
        for tok in tokens:
            tok.is_revoked = True
        self.db.flush()
