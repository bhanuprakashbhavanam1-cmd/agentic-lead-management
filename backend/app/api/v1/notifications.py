import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundException
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import MessageAck
from app.schemas.scheduling import NotificationListOut, NotificationOut
from app.services.notification_service import (
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationListOut)
def get_notifications(
    unread_only: bool = False,
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListOut:
    items, unread_count = list_notifications(
        db, current_user, unread_only=unread_only, limit=limit
    )
    return NotificationListOut(
        items=[NotificationOut.model_validate(item) for item in items],
        unread_count=unread_count,
    )


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_one_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    notif = mark_notification_read(db, current_user, notification_id)
    if notif is None:
        raise NotFoundException("Notification", str(notification_id))
    db.commit()
    return NotificationOut.model_validate(notif)


@router.patch("/read-all", response_model=MessageAck)
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageAck:
    updated = mark_all_notifications_read(db, current_user)
    db.commit()
    return MessageAck(message=f"Marked {updated} notification(s) as read")
