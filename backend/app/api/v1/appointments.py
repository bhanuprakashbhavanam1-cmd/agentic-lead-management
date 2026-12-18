import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import AppException, ForbiddenException, NotFoundException
from app.database.session import get_db
from app.domain.enums import AppointmentStatus, UserRole
from app.integrations.calendar.adapter import CalendarAPIError
from app.models.appointment import Appointment
from app.models.user import User
from app.repositories.lead_repository import LeadRepository
from app.schemas.scheduling import (
    AppointmentCreateRequest,
    AppointmentOut,
    AppointmentSlotOut,
    CancelAppointmentRequest,
    RescheduleAppointmentRequest,
    SearchSlotsRequest,
    SelectSlotRequest,
)
from app.services.appointment_service import AppointmentService, serialize_appointment
from app.services.google_calendar_service import GoogleCalendarService
from app.services.notification_service import get_workspace_settings

router = APIRouter(prefix="/appointments", tags=["Appointments"])


def _assert_appointment_access(appt: Appointment, current_user: User) -> None:
    if appt.workspace_id != current_user.workspace_id:
        raise NotFoundException("Appointment", str(appt.id))
    if current_user.role == UserRole.SALES_AGENT.value:
        if appt.lead and appt.lead.owner_id != current_user.id and appt.created_by != current_user.id:
            raise ForbiddenException("You do not have access to this appointment")


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: AppointmentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    if payload.idempotency_key:
        existing = db.scalar(
            select(Appointment).where(
                Appointment.workspace_id == current_user.workspace_id,
                Appointment.idempotency_key == payload.idempotency_key,
            )
        )
        if existing is not None:
            return serialize_appointment(
                AppointmentService(db).get_appointment(current_user.workspace_id, existing.id)
            )

    lead = LeadRepository(db).get_by_id(current_user.workspace_id, payload.lead_id)
    if lead is None:
        raise NotFoundException("Lead", str(payload.lead_id))

    ws_settings = get_workspace_settings(db, current_user.workspace_id)
    sched = ws_settings.get("scheduling", {})
    eff_tz = payload.timezone or sched.get("workspaceTimezone") or "UTC"
    eff_dur = payload.duration_minutes or sched.get("defaultDurationMinutes") or 30

    appt = Appointment(
        workspace_id=current_user.workspace_id,
        lead_id=lead.id,
        conversation_id=payload.conversation_id,
        title=payload.meeting_purpose or f"Consultation – {lead.company or lead.name}",
        description=payload.message_text,
        customer_email=str(payload.customer_email) if payload.customer_email else lead.email,
        timezone=eff_tz,
        duration_minutes=int(eff_dur),
        requested_date=payload.preferred_date,
        requested_start_time=payload.preferred_start_time,
        requested_end_time=payload.preferred_end_time,
        idempotency_key=payload.idempotency_key,
        created_by=current_user.id,
    )
    db.add(appt)
    db.flush()

    svc = AppointmentService(db)
    appt, _, _ = svc.search_and_propose_slots(
        appt,
        preferred_date=payload.preferred_date,
        start_hhmm=payload.preferred_start_time,
        end_hhmm=payload.preferred_end_time,
        timezone_name=eff_tz,
        duration_minutes=int(eff_dur),
        actor=current_user,
    )
    db.commit()
    return serialize_appointment(svc.get_appointment(current_user.workspace_id, appt.id))


@router.get("", response_model=list[AppointmentOut])
def list_appointments(
    status_filter: str | None = Query(default=None, alias="status"),
    lead_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AppointmentOut]:
    items = AppointmentService(db).list_appointments(
        current_user.workspace_id,
        status=status_filter,
        lead_id=lead_id,
        conversation_id=conversation_id,
    )
    if current_user.role == UserRole.SALES_AGENT.value:
        items = [
            a
            for a in items
            if (a.lead and a.lead.owner_id == current_user.id) or a.created_by == current_user.id
        ]
    return [serialize_appointment(a) for a in items]


@router.get("/{appointment_id}", response_model=AppointmentOut)
def get_appointment(
    appointment_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    appt = AppointmentService(db).get_appointment(current_user.workspace_id, appointment_id)
    _assert_appointment_access(appt, current_user)
    return serialize_appointment(appt)


@router.get("/{appointment_id}/availability", response_model=list[AppointmentSlotOut])
def get_appointment_availability(
    appointment_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AppointmentSlotOut]:
    appt = AppointmentService(db).get_appointment(current_user.workspace_id, appointment_id)
    _assert_appointment_access(appt, current_user)
    return [AppointmentSlotOut.model_validate(s) for s in appt.slots]


@router.post("/{appointment_id}/search-slots", response_model=AppointmentOut)
def search_appointment_slots(
    appointment_id: uuid.UUID,
    payload: SearchSlotsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    svc = AppointmentService(db)
    appt = svc.get_appointment(current_user.workspace_id, appointment_id)
    _assert_appointment_access(appt, current_user)
    appt, _, _ = svc.search_and_propose_slots(
        appt,
        preferred_date=payload.preferred_date,
        start_hhmm=payload.preferred_start_time,
        end_hhmm=payload.preferred_end_time,
        timezone_name=payload.timezone,
        duration_minutes=payload.duration_minutes,
        search_alternative_days=payload.search_alternative_days,
        actor=current_user,
    )
    db.commit()
    return serialize_appointment(svc.get_appointment(current_user.workspace_id, appt.id))


@router.post("/{appointment_id}/select-slot", response_model=AppointmentOut)
def select_appointment_slot(
    appointment_id: uuid.UUID,
    payload: SelectSlotRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    appt = AppointmentService(db).select_slot(
        current_user.workspace_id, appointment_id, payload.slot_id, current_user
    )
    db.commit()
    return serialize_appointment(appt)


@router.post("/{appointment_id}/reschedule", response_model=AppointmentOut)
def reschedule_appointment(
    appointment_id: uuid.UUID,
    payload: RescheduleAppointmentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    svc = AppointmentService(db)
    existing = svc.get_appointment(current_user.workspace_id, appointment_id)
    _assert_appointment_access(existing, current_user)
    new_appt, _, _ = svc.initiate_reschedule(
        existing,
        preferred_date=payload.preferred_date,
        start_hhmm=payload.preferred_start_time,
        end_hhmm=payload.preferred_end_time,
        timezone_name=payload.timezone,
        duration_minutes=payload.duration_minutes,
        reason=payload.reason or payload.message_text,
        actor=current_user,
    )
    db.commit()
    return serialize_appointment(svc.get_appointment(current_user.workspace_id, new_appt.id))


@router.post("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(
    appointment_id: uuid.UUID,
    payload: CancelAppointmentRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    svc = AppointmentService(db)
    appt = svc.get_appointment(current_user.workspace_id, appointment_id)
    cancelled = svc.cancel_appointment(appt, reason=payload.reason, actor=current_user)
    db.commit()
    return serialize_appointment(cancelled)


@router.post("/{appointment_id}/reconcile-meet", response_model=AppointmentOut)
def reconcile_meeting_status(
    appointment_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    svc = AppointmentService(db)
    appt = svc.get_appointment(current_user.workspace_id, appointment_id)
    _assert_appointment_access(appt, current_user)
    if not appt.calendar_event_id or not appt.calendar_id:
        raise AppException(
            message="Appointment does not have an external Google Calendar event ID.",
            status_code=400,
            code="missing_calendar_event",
        )
    try:
        ev = GoogleCalendarService(db).get_event(
            appt.workspace_id,
            calendar_id=appt.calendar_id,
            event_id=appt.calendar_event_id,
        )
    except CalendarAPIError as exc:
        raise AppException(message=exc.message, status_code=502, code="calendar_sync_failed") from exc

    if ev is None or ev.get("status") == "cancelled":
        svc.cancel_appointment(
            appt,
            reason="Synchronized external cancellation from Google Calendar.",
            actor=current_user,
        )
    elif ev.get("meeting_url") and appt.status == AppointmentStatus.MEETING_LINK_PENDING.value:
        appt.meeting_url = ev["meeting_url"]
        appt.status = AppointmentStatus.BOOKED.value
        appt.last_error = None
        svc.prepare_confirmation_email(appt, actor=current_user)

    db.commit()
    return serialize_appointment(svc.get_appointment(current_user.workspace_id, appt.id))
