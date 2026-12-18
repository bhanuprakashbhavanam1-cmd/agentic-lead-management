import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import AppException, NotFoundException
from app.database.session import get_db
from app.domain.enums import ApprovalStatus, ApprovalType, UserRole
from app.models.user import User
from app.repositories.approval_repository import ApprovalRepository
from app.schemas.approval import (
    ApprovalAssignRequest,
    ApprovalDecisionRequest,
    ApprovalEditRequest,
    ApprovalOut,
)
from app.services.appointment_service import AppointmentService
from app.services.approval_service import ApprovalService, serialize_approval

router = APIRouter(prefix="/approvals", tags=["Approvals"])


@router.get("", response_model=list[ApprovalOut])
def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    approval_type: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApprovalOut]:
    items = ApprovalRepository(db).list_approvals(
        current_user.workspace_id,
        status=status_filter,
        approval_type=approval_type,
    )
    return [serialize_approval(a) for a in items]


@router.get("/{approval_id}", response_model=ApprovalOut)
def get_approval(
    approval_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalOut:
    approval = ApprovalRepository(db).get_by_id(current_user.workspace_id, approval_id)
    if approval is None:
        raise NotFoundException("Approval", str(approval_id))
    return serialize_approval(approval)


@router.post("/{approval_id}/approve", response_model=ApprovalOut)
def approve_request(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> ApprovalOut:
    approval = ApprovalService(db).decide(
        approval_id, ApprovalStatus.APPROVED, payload, current_user
    )
    db.commit()
    return serialize_approval(approval)


@router.post("/{approval_id}/reject", response_model=ApprovalOut)
def reject_request(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> ApprovalOut:
    approval = ApprovalService(db).decide(
        approval_id, ApprovalStatus.REJECTED, payload, current_user
    )
    db.commit()
    return serialize_approval(approval)


@router.post("/{approval_id}/needs-info", response_model=ApprovalOut)
def request_more_info(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> ApprovalOut:
    approval = ApprovalService(db).decide(
        approval_id, ApprovalStatus.NEEDS_INFORMATION, payload, current_user
    )
    db.commit()
    return serialize_approval(approval)


@router.post("/{approval_id}/edit", response_model=ApprovalOut)
def edit_approval_response(
    approval_id: uuid.UUID,
    payload: ApprovalEditRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> ApprovalOut:
    ApprovalService(db).edit_response(
        approval_id, payload.suggested_response, current_user
    )
    db.commit()
    refreshed = ApprovalRepository(db).get_by_id(current_user.workspace_id, approval_id)
    assert refreshed is not None
    return serialize_approval(refreshed)


@router.post("/{approval_id}/assign", response_model=ApprovalOut)
def assign_approval(
    approval_id: uuid.UUID,
    payload: ApprovalAssignRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> ApprovalOut:
    approval = ApprovalService(db).assign(
        approval_id, payload.assigned_to_id, current_user
    )
    db.commit()
    return serialize_approval(approval)


@router.post("/{approval_id}/regenerate", response_model=ApprovalOut)
def regenerate_approval_email_draft(
    approval_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> ApprovalOut:
    approval = ApprovalRepository(db).get_by_id(current_user.workspace_id, approval_id)
    if approval is None:
        raise NotFoundException("Approval", str(approval_id))
    if approval.approval_type != ApprovalType.EMAIL_SEND.value:
        raise AppException(
            message="Draft regeneration is supported only for email_send approvals.",
            status_code=400,
            code="unsupported_approval_type",
        )
    appt_id_raw = (approval.metadata_json or {}).get("appointment_id")
    if not appt_id_raw:
        raise AppException(
            message="Approval is missing associated appointment reference.",
            status_code=400,
            code="missing_appointment_reference",
        )
    svc = AppointmentService(db)
    appt = svc.get_appointment(current_user.workspace_id, uuid.UUID(str(appt_id_raw)))
    _, new_approval = svc.prepare_confirmation_email(appt, actor=current_user, regenerate=True)
    db.commit()
    refreshed = ApprovalRepository(db).get_by_id(current_user.workspace_id, new_approval.id)
    assert refreshed is not None
    return serialize_approval(refreshed)
