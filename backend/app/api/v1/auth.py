from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_user
from app.core.exceptions import AppException, ConflictException
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.database.session import get_db
from app.domain.enums import UserRole
from app.models.integration import Integration, WorkspaceSettings
from app.models.user import RefreshToken, User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UpdateMeRequest,
    UserOut,
)
from app.schemas.common import MessageAck
from app.services.notification_service import DEFAULT_WORKSPACE_SETTINGS, record_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _issue_token_pair(db: Session, user: User) -> TokenResponse:
    settings = get_settings()
    access_token = create_access_token(
        subject=str(user.id),
        role=user.role,
        workspace_id=str(user.workspace_id),
    )
    refresh_token, token_hash, expires_at = create_refresh_token(
        subject=str(user.id),
        workspace_id=str(user.workspace_id),
    )
    UserRepository(db).save_refresh_token(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            is_revoked=False,
            created_at=datetime.now(timezone.utc),
        )
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.jwt_access_token_expire_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    settings = get_settings()
    repo = UserRepository(db)
    existing_count = repo.count_users()

    if existing_count > 0 and not settings.allow_initial_admin_register:
        raise AppException(
            message="Public registration is disabled. Ask an Admin to invite your account.",
            status_code=status.HTTP_403_FORBIDDEN,
            code="registration_disabled",
        )

    if repo.get_by_email(payload.email):
        raise ConflictException("An account with this email already exists")

    workspace = repo.get_default_workspace()
    if workspace is None:
        slug = payload.workspace_name.lower().replace(" ", "-")[:60]
        workspace = repo.create_workspace(name=payload.workspace_name, slug=slug)
        initial_settings = {
            **DEFAULT_WORKSPACE_SETTINGS,
            "general": {
                **DEFAULT_WORKSPACE_SETTINGS["general"],
                "companyName": workspace.name,
            },
        }
        db.add(
            WorkspaceSettings(
                workspace_id=workspace.id,
                settings_json=initial_settings,
            )
        )
        for provider in ("instagram", "website", "google_calendar", "microsoft_teams"):
            db.add(
                Integration(
                    workspace_id=workspace.id,
                    provider=provider,
                    connection_status="unconfigured",
                    configuration_metadata={},
                )
            )

    role = UserRole.ADMIN.value if existing_count == 0 else UserRole.SALES_AGENT.value
    user = repo.create_user(
        workspace_id=workspace.id,
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=role,
    )
    token_resp = _issue_token_pair(db, user)
    db.commit()
    return token_resp


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    repo = UserRepository(db)
    user = repo.get_by_email(payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )
    token_resp = _issue_token_pair(db, user)
    db.commit()
    return token_resp


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    repo = UserRepository(db)
    try:
        decoded = decode_token(payload.refresh_token)
        if decoded.get("type") != "refresh":
            raise ValueError("Invalid token type")
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        ) from exc

    token_hash = hash_token(payload.refresh_token)
    stored = repo.get_refresh_token_by_hash(token_hash)
    if stored is None or stored.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked or is unknown",
        )

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired",
        )

    # Rotate refresh token
    stored.is_revoked = True
    user = repo.get_by_id(stored.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer active",
        )

    token_resp = _issue_token_pair(db, user)
    db.commit()
    return token_resp


@router.post("/logout", response_model=MessageAck)
def logout(
    payload: LogoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageAck:
    repo = UserRepository(db)
    if payload.refresh_token:
        stored = repo.get_refresh_token_by_hash(hash_token(payload.refresh_token))
        if stored and stored.user_id == current_user.id:
            stored.is_revoked = True
    else:
        repo.revoke_user_refresh_tokens(current_user.id)
    db.commit()
    return MessageAck(message="Logged out successfully", id=current_user.id)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UpdateMeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    prev = {"full_name": current_user.full_name, "avatar_color": current_user.avatar_color}
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.avatar_color is not None:
        current_user.avatar_color = payload.avatar_color.strip()

    record_audit_log(
        db,
        workspace_id=current_user.workspace_id,
        actor_id=current_user.id,
        actor_label=current_user.full_name,
        action="profile_updated",
        entity_type="user",
        entity_id=str(current_user.id),
        previous_value=prev,
        new_value={
            "full_name": current_user.full_name,
            "avatar_color": current_user.avatar_color,
        },
    )
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)
