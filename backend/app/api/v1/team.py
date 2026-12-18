import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import ConflictException, NotFoundException
from app.core.security import hash_password
from app.database.session import get_db
from app.domain.enums import ApprovalStatus, LeadStatus, UserRole
from app.models.approval import Approval
from app.models.lead import Lead
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import InviteUserRequest, TeamMemberOut, UpdateUserRoleRequest
from app.services.notification_service import record_audit_log

router = APIRouter(prefix="/team", tags=["Team"])


@router.get("", response_model=list[TeamMemberOut])
def list_team(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TeamMemberOut]:
    users = UserRepository(db).list_by_workspace(current_user.workspace_id)
    results: list[TeamMemberOut] = []
    for member in users:
        assigned = int(
            db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(Lead.workspace_id == current_user.workspace_id, Lead.owner_id == member.id)
            )
            or 0
        )
        converted = int(
            db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(
                    Lead.workspace_id == current_user.workspace_id,
                    Lead.owner_id == member.id,
                    Lead.status == LeadStatus.CONVERTED.value,
                )
            )
            or 0
        )
        pending_approvals = int(
            db.scalar(
                select(func.count())
                .select_from(Approval)
                .where(
                    Approval.workspace_id == current_user.workspace_id,
                    Approval.assigned_to_id == member.id,
                    Approval.status == ApprovalStatus.PENDING.value,
                )
            )
            or 0
        )
        conv_rate = round((converted / assigned) * 100, 1) if assigned > 0 else 0.0
        results.append(
            TeamMemberOut(
                id=member.id,
                full_name=member.full_name,
                email=member.email,
                role=member.role,
                avatar_color=member.avatar_color,
                is_active=member.is_active,
                assigned_leads_count=assigned,
                pending_approvals_count=pending_approvals,
                conversion_rate=conv_rate,
                avg_response_time_mins=15 if assigned > 0 else 0,
            )
        )
    return results


@router.post("", response_model=TeamMemberOut, status_code=status.HTTP_201_CREATED)
def invite_member(
    payload: InviteUserRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> TeamMemberOut:
    repo = UserRepository(db)
    if repo.get_by_email(payload.email):
        raise ConflictException("A user with this email already exists")

    palette = ["#7167F8", "#16A37A", "#5595E8", "#E9A23B", "#A78BFA"]
    count = len(repo.list_by_workspace(current_user.workspace_id))
    user = repo.create_user(
        workspace_id=current_user.workspace_id,
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role.value,
        avatar_color=palette[count % len(palette)],
    )
    record_audit_log(
        db,
        workspace_id=current_user.workspace_id,
        actor_id=current_user.id,
        actor_label=current_user.full_name,
        action="team_member_created",
        entity_type="user",
        entity_id=str(user.id),
        new_value={"email": user.email, "role": user.role},
    )
    db.commit()
    return TeamMemberOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        avatar_color=user.avatar_color,
        is_active=user.is_active,
    )


@router.patch("/{member_id}", response_model=TeamMemberOut)
def update_member_role(
    member_id: uuid.UUID,
    payload: UpdateUserRoleRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> TeamMemberOut:
    repo = UserRepository(db)
    member = repo.get_by_id(member_id)
    if member is None or member.workspace_id != current_user.workspace_id:
        raise NotFoundException("TeamMember", str(member_id))

    prev_role = member.role
    member.role = payload.role.value
    if payload.is_active is not None:
        member.is_active = payload.is_active

    record_audit_log(
        db,
        workspace_id=current_user.workspace_id,
        actor_id=current_user.id,
        actor_label=current_user.full_name,
        action="team_member_updated",
        entity_type="user",
        entity_id=str(member.id),
        previous_value={"role": prev_role},
        new_value={"role": member.role, "is_active": member.is_active},
    )
    db.commit()
    return TeamMemberOut(
        id=member.id,
        full_name=member.full_name,
        email=member.email,
        role=member.role,
        avatar_color=member.avatar_color,
        is_active=member.is_active,
    )
