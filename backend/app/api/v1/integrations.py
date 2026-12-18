from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.domain.enums import UserRole
from app.models.user import User
from app.schemas.scheduling import (
    GoogleCalendarConnectResponse,
    GoogleCalendarInfo,
    GoogleCalendarSelectRequest,
    GoogleCalendarStatusOut,
)
from app.services.google_calendar_service import GoogleCalendarService

router = APIRouter(prefix="/integrations/google-calendar", tags=["Google Calendar Integration"])


@router.get("/connect", response_model=GoogleCalendarConnectResponse)
def connect_google_calendar(
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
) -> GoogleCalendarConnectResponse:
    # No DB write needed to mint signed OAuth state URL
    svc = GoogleCalendarService(db=None)  # type: ignore[arg-type]
    url, state = svc.create_oauth_connect_url(current_user)
    return GoogleCalendarConnectResponse(authorization_url=url, state=state)


@router.get("/callback")
def google_calendar_callback(
    code: str = Query(min_length=1),
    state: str = Query(min_length=1),
    format_mode: str | None = Query(default=None, alias="format"),
    db: Session = Depends(get_db),
):
    svc = GoogleCalendarService(db)
    integration = svc.handle_oauth_callback(code=code, state=state)
    db.commit()

    if format_mode == "json":
        return JSONResponse(
            content={
                "status": integration.connection_status,
                "selected_calendar_id": (integration.configuration_metadata or {}).get(
                    "selected_calendar_id"
                ),
            }
        )

    frontend_origin = get_settings().cors_origins[0]
    return RedirectResponse(
        url=f"{frontend_origin}/settings?tab=integrations&google_calendar=connected"
    )


@router.get("/status", response_model=GoogleCalendarStatusOut)
def get_google_calendar_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GoogleCalendarStatusOut:
    data = GoogleCalendarService(db).get_status(current_user.workspace_id)
    db.commit()
    return GoogleCalendarStatusOut(**data)


@router.get("/calendars", response_model=list[GoogleCalendarInfo])
def list_google_calendars(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[GoogleCalendarInfo]:
    items = GoogleCalendarService(db).list_calendars(current_user.workspace_id)
    db.commit()
    return [GoogleCalendarInfo(**item) for item in items]


@router.post("/select-calendar", response_model=GoogleCalendarStatusOut)
def select_google_calendar(
    payload: GoogleCalendarSelectRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> GoogleCalendarStatusOut:
    data = GoogleCalendarService(db).select_calendar(
        current_user.workspace_id,
        payload.calendar_id,
        payload.calendar_name,
        current_user,
    )
    db.commit()
    return GoogleCalendarStatusOut(**data)


@router.delete("/disconnect", response_model=GoogleCalendarStatusOut)
def disconnect_google_calendar(
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> GoogleCalendarStatusOut:
    data = GoogleCalendarService(db).disconnect(current_user.workspace_id, current_user)
    db.commit()
    return GoogleCalendarStatusOut(**data)
