import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException, ForbiddenException, NotFoundException
from app.domain.enums import (
    AppointmentStatus,
    ApprovalStatus,
    ApprovalType,
    ConversationStatus,
    LeadStatus,
    MessageSenderType,
    NotificationType,
    SlotAvailabilityStatus,
    UserRole,
)
from app.integrations.calendar.adapter import CalendarAPIError
from app.integrations.email.adapter import EmailAdapter
from app.models.appointment import Appointment, AppointmentSlot
from app.models.approval import Approval
from app.models.conversation import Conversation
from app.models.integration import FollowUpTask
from app.models.lead import Lead
from app.models.message import Message
from app.models.user import User
from app.schemas.scheduling import AppointmentOut, AppointmentSlotOut
from app.services.google_calendar_service import GoogleCalendarService
from app.services.notification_service import (
    create_notification,
    get_workspace_settings,
    record_activity,
    record_audit_log,
    resolve_company_name,
)
from app.services.scheduling_rules import (
    compute_available_slots,
    compute_window_bounds,
    resolve_date_expression,
)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def serialize_appointment(appt: Appointment) -> AppointmentOut:
    return AppointmentOut(
        id=appt.id,
        workspace_id=appt.workspace_id,
        lead_id=appt.lead_id,
        lead_name=appt.lead.name if appt.lead else None,
        company=appt.lead.company if appt.lead else None,
        conversation_id=appt.conversation_id,
        calendar_integration_id=appt.calendar_integration_id,
        calendar_id=appt.calendar_id,
        calendar_event_id=appt.calendar_event_id,
        meeting_url=appt.meeting_url,
        title=appt.title,
        description=appt.description,
        customer_email=appt.customer_email,
        start_time=appt.start_time,
        end_time=appt.end_time,
        timezone=appt.timezone,
        duration_minutes=appt.duration_minutes,
        requested_date=appt.requested_date,
        date_expression=appt.date_expression,
        requested_start_time=appt.requested_start_time,
        requested_end_time=appt.requested_end_time,
        extraction_confidence=appt.extraction_confidence,
        ai_explanation=appt.ai_explanation,
        extracted_payload=appt.extracted_payload or {},
        status=appt.status,
        booking_approval_id=appt.booking_approval_id,
        email_approval_id=appt.email_approval_id,
        confirmation_message_id=appt.confirmation_message_id,
        rescheduled_from_id=appt.rescheduled_from_id,
        cancellation_reason=appt.cancellation_reason,
        last_error=appt.last_error,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
        slots=[AppointmentSlotOut.model_validate(s) for s in appt.slots],
    )


class AppointmentService:
    def __init__(
        self,
        db: Session,
        *,
        calendar_service: GoogleCalendarService | None = None,
        email_adapter: EmailAdapter | None = None,
    ) -> None:
        self.db = db
        self.calendar_service = calendar_service or GoogleCalendarService(db)
        self.email_adapter = email_adapter or EmailAdapter()

    def get_appointment(self, workspace_id: uuid.UUID, appointment_id: uuid.UUID) -> Appointment:
        appt = self.db.scalar(
            select(Appointment)
            .options(joinedload(Appointment.lead), joinedload(Appointment.slots))
            .where(Appointment.workspace_id == workspace_id, Appointment.id == appointment_id)
        )
        if appt is None:
            raise NotFoundException("Appointment", str(appointment_id))
        return appt

    def list_appointments(
        self,
        workspace_id: uuid.UUID,
        *,
        status: str | None = None,
        lead_id: uuid.UUID | None = None,
        conversation_id: uuid.UUID | None = None,
    ) -> list[Appointment]:
        stmt = (
            select(Appointment)
            .options(joinedload(Appointment.lead), joinedload(Appointment.slots))
            .where(Appointment.workspace_id == workspace_id)
        )
        if status and status != "all":
            stmt = stmt.where(Appointment.status == status)
        if lead_id:
            stmt = stmt.where(Appointment.lead_id == lead_id)
        if conversation_id:
            stmt = stmt.where(Appointment.conversation_id == conversation_id)
        stmt = stmt.order_by(Appointment.created_at.desc())
        return list(self.db.scalars(stmt).unique())

    def _internal_busy_intervals(
        self, workspace_id: uuid.UUID, *, exclude_appointment_id: uuid.UUID | None = None
    ) -> list[tuple[datetime, datetime]]:
        active_statuses = [
            AppointmentStatus.BOOKED.value,
            AppointmentStatus.BOOKING_IN_PROGRESS.value,
            AppointmentStatus.MEETING_LINK_PENDING.value,
        ]
        stmt = select(Appointment).where(
            Appointment.workspace_id == workspace_id,
            Appointment.status.in_(active_statuses),
            Appointment.start_time.is_not(None),
            Appointment.end_time.is_not(None),
        )
        if exclude_appointment_id:
            stmt = stmt.where(Appointment.id != exclude_appointment_id)
        intervals: list[tuple[datetime, datetime]] = []
        for row in self.db.scalars(stmt):
            if row.start_time and row.end_time:
                intervals.append((row.start_time, row.end_time))
        return intervals

    def search_and_propose_slots(
        self,
        appointment: Appointment,
        *,
        preferred_date: str | None = None,
        date_expression: str | None = None,
        start_hhmm: str | None = None,
        end_hhmm: str | None = None,
        timezone_name: str | None = None,
        duration_minutes: int | None = None,
        search_alternative_days: int = 0,
        actor: User | None = None,
    ) -> tuple[Appointment, Approval | None, str | None]:
        ws_settings = get_workspace_settings(self.db, appointment.workspace_id)
        sched = ws_settings.get("scheduling", {})

        eff_tz = timezone_name or appointment.timezone or sched.get("workspaceTimezone")
        if not eff_tz:
            appointment.status = AppointmentStatus.NEEDS_CLARIFICATION.value
            self.db.flush()
            return appointment, None, "Timezone is not configured; clarification required."

        eff_duration = (
            duration_minutes
            or appointment.duration_minutes
            or sched.get("defaultDurationMinutes")
        )
        if not eff_duration:
            appointment.status = AppointmentStatus.NEEDS_CLARIFICATION.value
            self.db.flush()
            return appointment, None, "Meeting duration is required; clarification needed."

        eff_start = start_hhmm or appointment.requested_start_time or sched.get("workingHoursStart") or "09:00"
        eff_end = end_hhmm or appointment.requested_end_time or sched.get("workingHoursEnd") or "18:00"

        date_res = resolve_date_expression(
            preferred_date=preferred_date or appointment.requested_date,
            date_expression=date_expression or appointment.date_expression,
            tz_name=eff_tz,
        )
        if not date_res.valid or date_res.resolved_date is None:
            appointment.status = AppointmentStatus.NEEDS_CLARIFICATION.value
            appointment.last_error = date_res.clarification_reason
            self.db.flush()
            return appointment, None, date_res.clarification_reason

        appointment.status = AppointmentStatus.CHECKING_AVAILABILITY.value
        appointment.timezone = eff_tz
        appointment.duration_minutes = int(eff_duration)
        appointment.requested_date = date_res.resolved_date.isoformat()
        appointment.requested_start_time = eff_start
        appointment.requested_end_time = eff_end
        self.db.flush()

        candidate_dates = [
            date_res.resolved_date + timedelta(days=offset)
            for offset in range(0, max(0, search_alternative_days) + 1)
        ]

        collected_slots: list[tuple[datetime, datetime]] = []
        cal_id: str | None = None
        integration_id: uuid.UUID | None = None
        last_reason: str | None = None

        for target_d in candidate_dates:
            win_start, win_end, win_err = compute_window_bounds(
                target_date=target_d,
                start_hhmm=eff_start,
                end_hhmm=eff_end,
                tz_name=eff_tz,
            )
            if win_err or win_start is None or win_end is None:
                last_reason = win_err
                continue

            try:
                google_busy, cal_id, integration_id = self.calendar_service.check_free_busy(
                    appointment.workspace_id,
                    time_min=win_start,
                    time_max=win_end,
                    timezone_name=eff_tz,
                )
            except (CalendarAPIError, AppException) as exc:
                err_msg = getattr(exc, "message", str(exc))
                appointment.status = AppointmentStatus.BOOKING_FAILED.value
                appointment.last_error = err_msg
                record_activity(
                    self.db,
                    workspace_id=appointment.workspace_id,
                    lead_id=appointment.lead_id,
                    actor="System",
                    event_type="calendar_availability_failed",
                    event_label="Google Calendar Availability Check Failed",
                    result="Error",
                    description=err_msg,
                    metadata={"appointment_id": str(appointment.id)},
                )
                self.db.flush()
                return appointment, None, err_msg

            internal_busy = self._internal_busy_intervals(
                appointment.workspace_id, exclude_appointment_id=appointment.id
            )
            slots, slot_err = compute_available_slots(
                window_start=win_start,
                window_end=win_end,
                timezone_name=eff_tz,
                duration_minutes=int(eff_duration),
                busy_intervals=[*google_busy, *internal_busy],
                scheduling_rules=sched,
            )
            if slots:
                collected_slots.extend(slots)
                max_slots = int(sched.get("maxSlotsToDisplay") or 6)
                collected_slots = collected_slots[:max_slots]
                break
            last_reason = slot_err

        appointment.calendar_id = cal_id
        appointment.calendar_integration_id = integration_id

        # Mark previous unbooked slots as expired
        for old_slot in appointment.slots:
            if old_slot.availability_status != SlotAvailabilityStatus.BOOKED.value:
                old_slot.availability_status = SlotAvailabilityStatus.EXPIRED.value
                old_slot.selected = False

        if not collected_slots:
            appointment.status = AppointmentStatus.AWAITING_SLOT_SELECTION.value
            appointment.last_error = last_reason or "No available slots found."
            record_activity(
                self.db,
                workspace_id=appointment.workspace_id,
                lead_id=appointment.lead_id,
                actor="System",
                event_type="calendar_availability_checked",
                event_label="Google Calendar availability checked.",
                result="Warning",
                description=appointment.last_error,
                metadata={"appointment_id": str(appointment.id), "slots_found": 0},
            )
            create_notification(
                self.db,
                workspace_id=appointment.workspace_id,
                notification_type=NotificationType.AVAILABILITY_CHECKED.value,
                title=f"No Open Slots for {appointment.lead.name if appointment.lead else 'Lead'}",
                description=appointment.last_error,
                related_lead_id=appointment.lead_id,
                related_conversation_id=appointment.conversation_id,
                related_appointment_id=appointment.id,
            )
            self.db.flush()
            return appointment, None, appointment.last_error

        expiry_hours = int(sched.get("approvalExpiryHours") or 24)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=expiry_hours)
        created_slots: list[AppointmentSlot] = []
        for idx, (s_utc, e_utc) in enumerate(collected_slots):
            slot = AppointmentSlot(
                workspace_id=appointment.workspace_id,
                appointment_id=appointment.id,
                start_time=s_utc,
                end_time=e_utc,
                timezone=eff_tz,
                availability_status=SlotAvailabilityStatus.AVAILABLE.value,
                selected=(idx == 0),
                expires_at=expires_at,
                created_at=datetime.now(timezone.utc),
            )
            self.db.add(slot)
            created_slots.append(slot)
        self.db.flush()
        self.db.expire(appointment, ["slots"])

        tz_obj = ZoneInfo(eff_tz)
        slot_summaries = [
            {
                "slot_id": str(s.id),
                "start_time": s.start_time.isoformat(),
                "end_time": s.end_time.isoformat(),
                "local_label": (
                    f"{s.start_time.astimezone(tz_obj).strftime('%a %d %b, %I:%M %p')} – "
                    f"{s.end_time.astimezone(tz_obj).strftime('%I:%M %p')} ({eff_tz})"
                ),
                "selected": s.selected,
            }
            for s in created_slots
        ]

        lead = appointment.lead
        assigned_reviewer_id = lead.owner_id if lead else (actor.id if actor else None)
        assigned_reviewer_name = (
            lead.owner.full_name
            if lead and getattr(lead, "owner", None)
            else (actor.full_name if actor else "Team Reviewer")
        )

        # Supersede any old pending booking approval on this appointment
        if appointment.booking_approval_id:
            old_appr = self.db.scalar(
                select(Approval).where(Approval.id == appointment.booking_approval_id)
            )
            if old_appr and old_appr.status == ApprovalStatus.PENDING.value:
                old_appr.status = ApprovalStatus.CANCELLED.value

        approval = Approval(
            workspace_id=appointment.workspace_id,
            lead_id=appointment.lead_id,
            conversation_id=appointment.conversation_id,
            approval_type=ApprovalType.APPOINTMENT_BOOKING.value,
            reason=(
                f"Approve meeting slot for {lead.name if lead else 'customer'} "
                f"on {appointment.requested_date} ({eff_start}–{eff_end} {eff_tz})"
            ),
            original_message=appointment.description or appointment.title,
            ai_analysis=appointment.ai_explanation
            or f"Found {len(created_slots)} available slot(s) in Google Calendar '{cal_id}'.",
            ai_recommendation=f"Suggested slot: {slot_summaries[0]['local_label']}",
            suggested_response="",
            confidence=appointment.extraction_confidence or 0.85,
            status=ApprovalStatus.PENDING.value,
            assigned_to_id=assigned_reviewer_id,
            expires_at=expires_at,
            metadata_json={
                "appointment_id": str(appointment.id),
                "calendar_id": cal_id,
                "timezone": eff_tz,
                "requested_date": appointment.requested_date,
                "requested_time_range": f"{eff_start}–{eff_end}",
                "duration_minutes": appointment.duration_minutes,
                "suggested_slot_id": str(created_slots[0].id),
                "selected_slot_id": str(created_slots[0].id),
                "slots": slot_summaries,
            },
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(approval)
        self.db.flush()

        appointment.booking_approval_id = approval.id
        appointment.status = AppointmentStatus.AWAITING_BOOKING_APPROVAL.value
        appointment.last_error = None
        if lead:
            lead.status = LeadStatus.PENDING_APPROVAL.value
            lead.human_review_required = True

        record_activity(
            self.db,
            workspace_id=appointment.workspace_id,
            lead_id=appointment.lead_id,
            actor="System",
            event_type="calendar_availability_checked",
            event_label="Google Calendar availability checked.",
            description=(
                f"Checked calendar '{cal_id}' for {appointment.requested_date} ({eff_start}–{eff_end} {eff_tz}); "
                f"found {len(created_slots)} open slot(s)."
            ),
            metadata={"appointment_id": str(appointment.id), "slots": slot_summaries},
        )
        record_activity(
            self.db,
            workspace_id=appointment.workspace_id,
            lead_id=appointment.lead_id,
            actor="System",
            event_type="appointment_awaiting_approval",
            event_label=f"Appointment is awaiting approval from {assigned_reviewer_name}.",
            result="Requires Review",
            description=approval.reason,
            metadata={"appointment_id": str(appointment.id), "approval_id": str(approval.id)},
        )
        create_notification(
            self.db,
            workspace_id=appointment.workspace_id,
            notification_type=NotificationType.AVAILABILITY_CHECKED.value,
            title="Google Calendar Availability Checked",
            description=f"Found {len(created_slots)} available slot(s) for {lead.name if lead else 'lead'}.",
            related_lead_id=appointment.lead_id,
            related_conversation_id=appointment.conversation_id,
            related_appointment_id=appointment.id,
            related_approval_id=approval.id,
        )
        create_notification(
            self.db,
            workspace_id=appointment.workspace_id,
            recipient_user_id=assigned_reviewer_id,
            notification_type=NotificationType.APPOINTMENT_AWAITING_APPROVAL.value,
            title=f"Appointment Approval Needed: {lead.name if lead else 'Lead'}",
            description=f"{len(created_slots)} slot(s) ready for review ({slot_summaries[0]['local_label']}).",
            related_lead_id=appointment.lead_id,
            related_conversation_id=appointment.conversation_id,
            related_appointment_id=appointment.id,
            related_approval_id=approval.id,
        )
        self.db.flush()
        return self.get_appointment(appointment.workspace_id, appointment.id), approval, None

    def select_slot(
        self, workspace_id: uuid.UUID, appointment_id: uuid.UUID, slot_id: uuid.UUID, actor: User
    ) -> Appointment:
        appt = self.get_appointment(workspace_id, appointment_id)
        target = next((s for s in appt.slots if s.id == slot_id), None)
        if target is None:
            raise NotFoundException("AppointmentSlot", str(slot_id))
        if target.availability_status in {
            SlotAvailabilityStatus.UNAVAILABLE.value,
            SlotAvailabilityStatus.EXPIRED.value,
        }:
            raise AppException(
                message="Selected slot is no longer available or has expired.",
                status_code=409,
                code="slot_unavailable",
            )
        if appt.status == AppointmentStatus.BOOKED.value:
            raise AppException(
                message="Appointment is already booked; use reschedule to change time.",
                status_code=409,
                code="appointment_already_booked",
            )

        for slot in appt.slots:
            slot.selected = slot.id == slot_id
            if slot.id == slot_id and slot.availability_status == SlotAvailabilityStatus.AVAILABLE.value:
                slot.availability_status = SlotAvailabilityStatus.SELECTED.value
            elif slot.id != slot_id and slot.availability_status == SlotAvailabilityStatus.SELECTED.value:
                slot.availability_status = SlotAvailabilityStatus.AVAILABLE.value

        if appt.booking_approval_id:
            appr = self.db.scalar(select(Approval).where(Approval.id == appt.booking_approval_id))
            if appr:
                meta = dict(appr.metadata_json or {})
                meta["selected_slot_id"] = str(slot_id)
                for entry in meta.get("slots", []):
                    entry["selected"] = entry.get("slot_id") == str(slot_id)
                appr.metadata_json = meta

        record_audit_log(
            self.db,
            workspace_id=workspace_id,
            actor_id=actor.id,
            actor_label=actor.full_name,
            action="appointment_slot_selected",
            entity_type="appointment",
            entity_id=str(appt.id),
            new_value={"selected_slot_id": str(slot_id)},
        )
        self.db.flush()
        return self.get_appointment(workspace_id, appointment_id)

    def approve_and_book(
        self,
        approval: Approval,
        reviewer: User,
        *,
        selected_slot_id: uuid.UUID | None = None,
        decision_reason: str | None = None,
    ) -> Appointment:
        if reviewer.role not in {UserRole.ADMIN.value, UserRole.MANAGER.value}:
            raise ForbiddenException("Only Admins or Managers can approve calendar bookings")

        if approval.workspace_id != reviewer.workspace_id:
            raise NotFoundException("Approval", str(approval.id))

        if approval.status not in {
            ApprovalStatus.PENDING.value,
            ApprovalStatus.NEEDS_INFORMATION.value,
        }:
            raise AppException(
                message=f"Approval '{approval.id}' has already been finalized ({approval.status})",
                status_code=409,
                code="approval_already_decided",
            )

        now = datetime.now(timezone.utc)
        if approval.expires_at and approval.expires_at.replace(tzinfo=timezone.utc) < now:
            approval.status = ApprovalStatus.CANCELLED.value
            approval.decision_reason = "Approval expired before booking"
            self.db.flush()
            raise AppException(
                message="Booking approval has expired; please re-check Google Calendar availability.",
                status_code=409,
                code="approval_expired",
            )

        appt_id_raw = (approval.metadata_json or {}).get("appointment_id")
        if not appt_id_raw:
            raise AppException(
                message="Approval record is missing associated appointment reference",
                status_code=400,
                code="missing_appointment_reference",
            )
        appt = self.get_appointment(reviewer.workspace_id, uuid.UUID(str(appt_id_raw)))

        if appt.status == AppointmentStatus.BOOKED.value and appt.calendar_event_id:
            raise AppException(
                message="Appointment is already booked; duplicate booking prevented.",
                status_code=409,
                code="duplicate_booking_prevented",
            )
        if appt.status == AppointmentStatus.BOOKING_IN_PROGRESS.value:
            raise AppException(
                message="Appointment booking is currently in progress.",
                status_code=409,
                code="booking_in_progress",
            )

        # Resolve selected slot
        slot_id = selected_slot_id
        if slot_id is None:
            meta_slot = (approval.metadata_json or {}).get("selected_slot_id")
            if meta_slot:
                slot_id = uuid.UUID(str(meta_slot))
        chosen_slot = (
            next((s for s in appt.slots if s.id == slot_id), None)
            if slot_id
            else next((s for s in appt.slots if s.selected), None)
        )
        if chosen_slot is None:
            raise AppException(
                message="No slot selected for booking.",
                status_code=400,
                code="slot_required",
            )
        if chosen_slot.expires_at and chosen_slot.expires_at.replace(tzinfo=timezone.utc) < now:
            chosen_slot.availability_status = SlotAvailabilityStatus.EXPIRED.value
            raise AppException(
                message="Selected slot expired; please search availability again.",
                status_code=409,
                code="slot_expired",
            )

        slot_start_utc = _as_utc(chosen_slot.start_time)
        slot_end_utc = _as_utc(chosen_slot.end_time)

        # Validate internal overlap before calling Google Calendar
        internal_busy = self._internal_busy_intervals(
            appt.workspace_id, exclude_appointment_id=appt.id
        )
        for b_start, b_end in internal_busy:
            if _as_utc(b_start) < slot_end_utc and _as_utc(b_end) > slot_start_utc:
                chosen_slot.availability_status = SlotAvailabilityStatus.UNAVAILABLE.value
                appt.status = AppointmentStatus.AWAITING_SLOT_SELECTION.value
                self.db.flush()
                raise AppException(
                    message="Selected slot conflicts with another booked appointment.",
                    status_code=409,
                    code="slot_conflict",
                )

        # Fresh FreeBusy recheck immediately before booking
        cal_id = appt.calendar_id or self.calendar_service.resolve_calendar_id(appt.workspace_id)
        try:
            busy_intervals, cal_id, integration_id = self.calendar_service.check_free_busy(
                appt.workspace_id,
                time_min=slot_start_utc,
                time_max=slot_end_utc,
                timezone_name=chosen_slot.timezone,
                calendar_id=cal_id,
            )
        except (CalendarAPIError, AppException) as exc:
            err_msg = getattr(exc, "message", str(exc))
            appt.status = AppointmentStatus.BOOKING_FAILED.value
            appt.last_error = err_msg
            create_notification(
                self.db,
                workspace_id=appt.workspace_id,
                notification_type=NotificationType.APPOINTMENT_BOOKING_FAILED.value,
                title="Appointment Booking Failed",
                description=err_msg,
                related_lead_id=appt.lead_id,
                related_conversation_id=appt.conversation_id,
                related_appointment_id=appt.id,
                related_approval_id=approval.id,
            )
            self.db.flush()
            raise AppException(
                message=f"Unable to verify live Google Calendar availability: {err_msg}",
                status_code=502,
                code="calendar_recheck_failed",
            ) from exc

        for b_start, b_end in busy_intervals:
            if _as_utc(b_start) < slot_end_utc and _as_utc(b_end) > slot_start_utc:
                chosen_slot.availability_status = SlotAvailabilityStatus.UNAVAILABLE.value
                chosen_slot.selected = False
                appt.status = AppointmentStatus.AWAITING_SLOT_SELECTION.value
                appt.last_error = "Selected slot became busy before booking confirmation."
                create_notification(
                    self.db,
                    workspace_id=appt.workspace_id,
                    notification_type=NotificationType.APPOINTMENT_BOOKING_FAILED.value,
                    title="Slot No Longer Available",
                    description=appt.last_error,
                    related_lead_id=appt.lead_id,
                    related_conversation_id=appt.conversation_id,
                    related_appointment_id=appt.id,
                    related_approval_id=approval.id,
                )
                self.db.flush()
                raise AppException(
                    message="Selected slot is no longer available in Google Calendar. Please select another slot.",
                    status_code=409,
                    code="slot_no_longer_available",
                )

        if not appt.customer_email and appt.lead and appt.lead.email:
            appt.customer_email = appt.lead.email
        if not appt.customer_email or not self.email_adapter.is_valid_email(appt.customer_email):
            raise AppException(
                message="A valid customer email address is required before creating a Google Calendar invite.",
                status_code=400,
                code="customer_email_required",
            )

        appt.status = AppointmentStatus.BOOKING_IN_PROGRESS.value
        appt.booking_request_id = appt.booking_request_id or f"leadpilot-{appt.id}-{chosen_slot.id}"
        appt.calendar_integration_id = integration_id
        self.db.flush()

        ws_settings = get_workspace_settings(self.db, appt.workspace_id)
        sched = ws_settings.get("scheduling", {})
        team_attendees = [
            str(e).strip()
            for e in (sched.get("internalTeamAttendees") or [])
            if isinstance(e, str) and self.email_adapter.is_valid_email(e)
        ]
        attendees = list(dict.fromkeys([appt.customer_email, *team_attendees]))
        lead = appt.lead
        event_desc = (
            f"LeadPilot AI Scheduled Consultation\n"
            f"Customer: {lead.name if lead else 'Customer'}\n"
            f"Company: {lead.company if lead and lead.company else 'N/A'}\n"
            f"Lead Reference: {lead.lead_code if lead else str(appt.lead_id)}\n"
            f"Purpose: {appt.title}\n\n"
            f"{appt.description or ''}"
        ).strip()

        try:
            event_res = self.calendar_service.create_event_with_meet(
                appt.workspace_id,
                calendar_id=cal_id,
                title=appt.title,
                description=event_desc,
                start_time=chosen_slot.start_time,
                end_time=chosen_slot.end_time,
                timezone_name=chosen_slot.timezone,
                attendees=attendees,
                request_id=appt.booking_request_id,
            )
        except (CalendarAPIError, AppException) as exc:
            err_msg = getattr(exc, "message", str(exc))
            appt.status = AppointmentStatus.BOOKING_FAILED.value
            appt.last_error = err_msg
            create_notification(
                self.db,
                workspace_id=appt.workspace_id,
                notification_type=NotificationType.APPOINTMENT_BOOKING_FAILED.value,
                title="Google Calendar Event Creation Failed",
                description=err_msg,
                related_lead_id=appt.lead_id,
                related_conversation_id=appt.conversation_id,
                related_appointment_id=appt.id,
                related_approval_id=approval.id,
            )
            self.db.flush()
            raise AppException(
                message=f"Failed to create Google Calendar event: {err_msg}",
                status_code=502,
                code="calendar_booking_failed",
            ) from exc

        event_id = event_res.get("event_id")
        meet_url = event_res.get("meeting_url")
        if not event_id:
            appt.status = AppointmentStatus.BOOKING_FAILED.value
            appt.last_error = "Google Calendar did not return an event ID."
            self.db.flush()
            raise AppException(
                message=appt.last_error,
                status_code=502,
                code="calendar_event_id_missing",
            )

        # If Meet link generation is initially pending, reconcile once via GET event
        if not meet_url:
            try:
                refreshed_event = self.calendar_service.get_event(
                    appt.workspace_id, calendar_id=cal_id, event_id=event_id
                )
                if refreshed_event and refreshed_event.get("meeting_url"):
                    meet_url = refreshed_event["meeting_url"]
            except CalendarAPIError:
                pass

        appt.calendar_id = cal_id
        appt.calendar_event_id = event_id
        appt.meeting_url = meet_url
        appt.start_time = chosen_slot.start_time
        appt.end_time = chosen_slot.end_time
        appt.timezone = chosen_slot.timezone
        chosen_slot.selected = True
        chosen_slot.availability_status = SlotAvailabilityStatus.BOOKED.value
        for slot in appt.slots:
            if slot.id != chosen_slot.id:
                slot.selected = False
                if slot.availability_status == SlotAvailabilityStatus.AVAILABLE.value:
                    slot.availability_status = SlotAvailabilityStatus.EXPIRED.value

        approval.status = ApprovalStatus.APPROVED.value
        approval.reviewed_by = reviewer.id
        approval.reviewed_at = now
        approval.decision_reason = decision_reason or "Approved calendar slot booking"

        if not meet_url:
            appt.status = AppointmentStatus.MEETING_LINK_PENDING.value
            appt.last_error = "Google Calendar event created; Google Meet link generation is pending."
            create_notification(
                self.db,
                workspace_id=appt.workspace_id,
                notification_type=NotificationType.APPOINTMENT_APPROVED.value,
                title="Appointment Approved (Meet Link Pending)",
                description=appt.last_error,
                related_lead_id=appt.lead_id,
                related_conversation_id=appt.conversation_id,
                related_appointment_id=appt.id,
                related_approval_id=approval.id,
            )
            self.db.flush()
            return self.get_appointment(appt.workspace_id, appt.id)

        appt.status = AppointmentStatus.BOOKED.value
        appt.last_error = None

        if lead:
            lead.human_review_required = False
            lead.status = LeadStatus.MEETING_BOOKED.value

        # If rescheduling from a previous booked appointment, cancel the previous calendar event safely AFTER new booking
        if appt.rescheduled_from_id:
            prev_appt = self.db.scalar(
                select(Appointment).where(Appointment.id == appt.rescheduled_from_id)
            )
            if prev_appt:
                if prev_appt.calendar_event_id and prev_appt.calendar_id:
                    try:
                        self.calendar_service.delete_event(
                            prev_appt.workspace_id,
                            calendar_id=prev_appt.calendar_id,
                            event_id=prev_appt.calendar_event_id,
                        )
                    except CalendarAPIError:
                        pass
                prev_appt.status = AppointmentStatus.CANCELLED.value
                prev_appt.cancellation_reason = f"Rescheduled to appointment {appt.id}"

        record_activity(
            self.db,
            workspace_id=appt.workspace_id,
            lead_id=appt.lead_id,
            user_id=reviewer.id,
            actor="Human",
            event_type="appointment_booked",
            event_label="Appointment successfully booked.",
            description=(
                f"Booked '{appt.title}' via Google Calendar ({event_id}) with Meet URL {meet_url}."
            ),
            metadata={
                "appointment_id": str(appt.id),
                "calendar_event_id": event_id,
                "meeting_url": meet_url,
                "start_time": appt.start_time.isoformat(),
                "end_time": appt.end_time.isoformat(),
                "timezone": appt.timezone,
            },
        )
        record_audit_log(
            self.db,
            workspace_id=appt.workspace_id,
            actor_id=reviewer.id,
            actor_label=reviewer.full_name,
            action="appointment_booked",
            entity_type="appointment",
            entity_id=str(appt.id),
            new_value={
                "calendar_event_id": event_id,
                "meeting_url": meet_url,
                "start_time": appt.start_time.isoformat(),
                "end_time": appt.end_time.isoformat(),
            },
        )
        create_notification(
            self.db,
            workspace_id=appt.workspace_id,
            notification_type=NotificationType.APPOINTMENT_APPROVED.value,
            title="Appointment Approved",
            description=f"{reviewer.full_name} approved meeting for {lead.name if lead else 'customer'}.",
            related_lead_id=appt.lead_id,
            related_conversation_id=appt.conversation_id,
            related_appointment_id=appt.id,
            related_approval_id=approval.id,
        )
        create_notification(
            self.db,
            workspace_id=appt.workspace_id,
            notification_type=NotificationType.APPOINTMENT_BOOKED.value,
            title="Appointment Successfully Booked",
            description=f"{appt.title} confirmed on Google Calendar.",
            related_lead_id=appt.lead_id,
            related_conversation_id=appt.conversation_id,
            related_appointment_id=appt.id,
        )
        create_notification(
            self.db,
            workspace_id=appt.workspace_id,
            notification_type=NotificationType.MEET_LINK_GENERATED.value,
            title="Google Meet Link Generated",
            description=f"Google Meet link ready: {meet_url}",
            related_lead_id=appt.lead_id,
            related_conversation_id=appt.conversation_id,
            related_appointment_id=appt.id,
        )

        # Prepare confirmation email draft + second human approval gate
        self.prepare_confirmation_email(appt, actor=reviewer)
        self.db.flush()
        return self.get_appointment(appt.workspace_id, appt.id)

    def prepare_confirmation_email(
        self,
        appt: Appointment,
        *,
        actor: User | None = None,
        regenerate: bool = False,
    ) -> tuple[Message, Approval]:
        if appt.status != AppointmentStatus.BOOKED.value or not appt.meeting_url or not appt.start_time or not appt.end_time:
            raise AppException(
                message="Cannot generate confirmation email until the appointment is booked with a Google Meet URL.",
                status_code=400,
                code="appointment_not_booked",
            )

        lead = appt.lead
        tz_obj = ZoneInfo(appt.timezone)
        local_start = _as_utc(appt.start_time).astimezone(tz_obj)
        local_end = _as_utc(appt.end_time).astimezone(tz_obj)
        date_str = local_start.strftime("%A, %d %B %Y")
        time_str = f"{local_start.strftime('%I:%M %p').lstrip('0')} – {local_end.strftime('%I:%M %p').lstrip('0')}"

        ws_settings = get_workspace_settings(self.db, appt.workspace_id)
        company_name = resolve_company_name(self.db, appt.workspace_id, ws_settings) or "Our Team"
        sender_name = (
            actor.full_name
            if actor
            else (lead.owner.full_name if lead and getattr(lead, "owner", None) else company_name)
        )
        first_name = lead.name.split(" ")[0] if lead and lead.name else "there"

        subject = f"Meeting Confirmed – {appt.title}"
        body = (
            f"Hi {first_name},\n\n"
            "Thank you for confirming your availability.\n\n"
            f"Your discussion regarding {appt.title} has been scheduled.\n\n"
            f"Date: {date_str}\n"
            f"Time: {time_str}\n"
            f"Timezone: {appt.timezone}\n\n"
            f"Google Meet:\n{appt.meeting_url}\n\n"
            "We look forward to discussing your requirements.\n\n"
            f"Best regards,\n{sender_name}\n{company_name}"
        )

        # Invalidate previous pending confirmation email approval if regenerating
        if regenerate and appt.email_approval_id:
            old_email_appr = self.db.scalar(
                select(Approval).where(Approval.id == appt.email_approval_id)
            )
            if old_email_appr and old_email_appr.status == ApprovalStatus.PENDING.value:
                old_email_appr.status = ApprovalStatus.CANCELLED.value

        conv_id = appt.conversation_id
        if conv_id is None:
            conv = self.db.scalar(
                select(Conversation).where(
                    Conversation.workspace_id == appt.workspace_id,
                    Conversation.lead_id == appt.lead_id,
                )
            )
            if conv:
                conv_id = conv.id
                appt.conversation_id = conv.id

        msg = Message(
            workspace_id=appt.workspace_id,
            conversation_id=conv_id,
            sender_type=MessageSenderType.AI_DRAFT.value,
            sender_name="LeadPilot AI Draft",
            subject=subject,
            content=body,
            message_type="confirmation_email",
            delivery_status="pending_approval",
            is_ai_generated=True,
            metadata_json={
                "appointment_id": str(appt.id),
                "recipient_email": appt.customer_email,
                "meeting_url": appt.meeting_url,
                "calendar_event_id": appt.calendar_event_id,
                "start_time": appt.start_time.isoformat(),
                "end_time": appt.end_time.isoformat(),
                "timezone": appt.timezone,
            },
            created_at=datetime.now(timezone.utc),
        )
        if conv_id:
            self.db.add(msg)
            self.db.flush()
            conv = self.db.scalar(select(Conversation).where(Conversation.id == conv_id))
            if conv:
                conv.status = ConversationStatus.AI_DRAFT_READY.value
                conv.updated_at = datetime.now(timezone.utc)

        expiry_hours = int(ws_settings.get("scheduling", {}).get("approvalExpiryHours") or 24)
        approval = Approval(
            workspace_id=appt.workspace_id,
            lead_id=appt.lead_id,
            conversation_id=conv_id,
            approval_type=ApprovalType.EMAIL_SEND.value,
            reason=f"Review and approve confirmation email to {appt.customer_email}",
            original_message=f"Booked meeting: {date_str} · {time_str} ({appt.timezone})",
            ai_analysis=(
                f"Prepared confirmation email for {lead.name if lead else 'customer'} "
                f"including Google Meet URL {appt.meeting_url}."
            ),
            ai_recommendation="Review recipient, date/time, and Google Meet link before sending.",
            suggested_response=body,
            confidence=0.98,
            status=ApprovalStatus.PENDING.value,
            assigned_to_id=lead.owner_id if lead else (actor.id if actor else None),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=expiry_hours),
            metadata_json={
                "appointment_id": str(appt.id),
                "message_id": str(msg.id) if conv_id else None,
                "recipient_email": appt.customer_email,
                "subject": subject,
                "appointment_date": date_str,
                "appointment_time": time_str,
                "timezone": appt.timezone,
                "meeting_url": appt.meeting_url,
                "calendar_event_id": appt.calendar_event_id,
                "is_ai_generated": True,
            },
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(approval)
        self.db.flush()

        appt.email_approval_id = approval.id
        if conv_id:
            appt.confirmation_message_id = msg.id

        record_activity(
            self.db,
            workspace_id=appt.workspace_id,
            lead_id=appt.lead_id,
            actor="AI",
            event_type="confirmation_email_ready",
            event_label="Meeting confirmation email is ready for review.",
            result="Requires Review",
            description=f"Confirmation email draft prepared for {appt.customer_email}.",
            metadata={"appointment_id": str(appt.id), "approval_id": str(approval.id)},
        )
        create_notification(
            self.db,
            workspace_id=appt.workspace_id,
            notification_type=NotificationType.CONFIRMATION_EMAIL_READY.value,
            title="Confirmation Email Draft Ready",
            description=f"Draft prepared for {lead.name if lead else 'customer'} ({appt.customer_email}).",
            related_lead_id=appt.lead_id,
            related_conversation_id=conv_id,
            related_appointment_id=appt.id,
            related_approval_id=approval.id,
        )
        create_notification(
            self.db,
            workspace_id=appt.workspace_id,
            recipient_user_id=approval.assigned_to_id,
            notification_type=NotificationType.EMAIL_AWAITING_APPROVAL.value,
            title=f"Email Approval Required: {lead.name if lead else 'Lead'}",
            description=f"Review and send confirmation email to {appt.customer_email}.",
            related_lead_id=appt.lead_id,
            related_conversation_id=conv_id,
            related_appointment_id=appt.id,
            related_approval_id=approval.id,
        )
        self.db.flush()
        return msg, approval

    def approve_and_send_email(
        self,
        *,
        reviewer: User,
        approval: Approval | None = None,
        message: Message | None = None,
        edited_subject: str | None = None,
        edited_content: str | None = None,
        decision_reason: str | None = None,
    ) -> tuple[Message | None, Approval | None]:
        if reviewer.role not in {UserRole.ADMIN.value, UserRole.MANAGER.value}:
            raise ForbiddenException("Only Admins or Managers can approve and send customer emails")

        if approval is None and message is not None:
            appt_id = (message.metadata_json or {}).get("appointment_id")
            if appt_id:
                appt = self.db.scalar(select(Appointment).where(Appointment.id == uuid.UUID(str(appt_id))))
                if appt and appt.email_approval_id:
                    approval = self.db.scalar(select(Approval).where(Approval.id == appt.email_approval_id))

        if approval is not None:
            if approval.workspace_id != reviewer.workspace_id:
                raise NotFoundException("Approval", str(approval.id))
            if approval.status not in {
                ApprovalStatus.PENDING.value,
                ApprovalStatus.NEEDS_INFORMATION.value,
            }:
                raise AppException(
                    message=f"Email approval '{approval.id}' has already been processed ({approval.status}).",
                    status_code=409,
                    code="approval_already_decided",
                )
            msg_id_raw = (approval.metadata_json or {}).get("message_id")
            if message is None and msg_id_raw:
                message = self.db.scalar(
                    select(Message).where(
                        Message.id == uuid.UUID(str(msg_id_raw)),
                        Message.workspace_id == reviewer.workspace_id,
                    )
                )

        if message is not None and message.delivery_status == "sent":
            raise AppException(
                message="Confirmation email has already been sent; duplicate send prevented.",
                status_code=409,
                code="duplicate_email_prevented",
            )

        lead_id = approval.lead_id if approval else None
        conv_id = approval.conversation_id if approval else (message.conversation_id if message else None)
        appt_id_raw = (
            (approval.metadata_json or {}).get("appointment_id")
            if approval
            else ((message.metadata_json or {}).get("appointment_id") if message else None)
        )
        appt = (
            self.get_appointment(reviewer.workspace_id, uuid.UUID(str(appt_id_raw)))
            if appt_id_raw
            else None
        )
        if appt and appt.status == AppointmentStatus.CANCELLED.value:
            raise AppException(
                message="Cannot send confirmation email for a cancelled appointment.",
                status_code=409,
                code="appointment_cancelled",
            )

        lead = (
            appt.lead
            if appt and appt.lead
            else (self.db.scalar(select(Lead).where(Lead.id == lead_id)) if lead_id else None)
        )
        if lead and lead.opted_out:
            raise AppException(
                message="Cannot send email to an opted-out contact.",
                status_code=403,
                code="contact_opted_out",
            )

        recipient = (
            (approval.metadata_json or {}).get("recipient_email")
            if approval
            else None
        ) or (appt.customer_email if appt else None) or (lead.email if lead else None)
        subject = (
            edited_subject
            or (message.subject if message else None)
            or ((approval.metadata_json or {}).get("subject") if approval else None)
            or (f"Meeting Confirmed – {appt.title}" if appt else "LeadPilot AI Follow-up")
        )
        body = (
            edited_content
            or (approval.suggested_response if approval else None)
            or (message.content if message else "")
        )

        if message is not None:
            message.subject = subject
            message.content = body

        idempotency_key = f"email-{message.id if message else (approval.id if approval else uuid.uuid4())}"
        res = self.email_adapter.send_email(
            recipient,
            subject,
            body,
            idempotency_key=idempotency_key,
        )

        now = datetime.now(timezone.utc)
        if not res.dispatched:
            if message is not None:
                message.delivery_status = res.status
            if appt is not None:
                appt.last_error = res.reason
            if lead is not None and res.status in {"rejected", "failed"}:
                self.db.add(
                    FollowUpTask(
                        workspace_id=reviewer.workspace_id,
                        lead_id=lead.id,
                        assigned_to_id=reviewer.id,
                        task_type="manual_email_followup",
                        title=f"Manual confirmation email follow-up for {lead.name}",
                        notes=res.reason,
                        status="Pending",
                        due_at=now + timedelta(hours=1),
                    )
                )
            create_notification(
                self.db,
                workspace_id=reviewer.workspace_id,
                notification_type=NotificationType.EMAIL_FAILED.value,
                title="Confirmation Email Delivery Failed",
                description=res.reason or "Email delivery failed.",
                related_lead_id=lead.id if lead else None,
                related_conversation_id=conv_id,
                related_appointment_id=appt.id if appt else None,
                related_approval_id=approval.id if approval else None,
            )
            self.db.flush()
            raise AppException(
                message=res.reason or "Email provider failed to send message.",
                status_code=400 if res.status in {"missing_recipient", "invalid_recipient", "unconfigured"} else 502,
                code=f"email_{res.status}",
            )

        # Delivered successfully
        if message is not None:
            message.sender_type = MessageSenderType.HUMAN.value
            message.sender_name = reviewer.full_name
            message.delivery_status = "sent"
            meta = dict(message.metadata_json or {})
            meta["external_message_id"] = res.external_id
            meta["sent_at"] = now.isoformat()
            message.metadata_json = meta

        if conv_id:
            conv = self.db.scalar(select(Conversation).where(Conversation.id == conv_id))
            if conv:
                conv.status = ConversationStatus.WAITING_ON_CUSTOMER.value
                conv.unread_count = 0
                conv.updated_at = now

        if approval is not None:
            approval.status = ApprovalStatus.APPROVED.value
            approval.reviewed_by = reviewer.id
            approval.reviewed_at = now
            approval.decision_reason = decision_reason or "Approved and sent confirmation email"
            approval.suggested_response = body
            meta = dict(approval.metadata_json or {})
            meta["subject"] = subject
            meta["external_message_id"] = res.external_id
            approval.metadata_json = meta

        record_activity(
            self.db,
            workspace_id=reviewer.workspace_id,
            lead_id=lead.id if lead else None,
            user_id=reviewer.id,
            actor="Human",
            event_type="email_sent",
            event_label="Confirmation email sent successfully.",
            description=f"Sent confirmation email to {recipient} (subject: '{subject}').",
            metadata={
                "appointment_id": str(appt.id) if appt else None,
                "external_message_id": res.external_id,
            },
        )
        record_audit_log(
            self.db,
            workspace_id=reviewer.workspace_id,
            actor_id=reviewer.id,
            actor_label=reviewer.full_name,
            action="confirmation_email_sent",
            entity_type="approval" if approval else "message",
            entity_id=str(approval.id if approval else (message.id if message else "")),
            new_value={"recipient": recipient, "subject": subject, "external_id": res.external_id},
        )
        create_notification(
            self.db,
            workspace_id=reviewer.workspace_id,
            notification_type=NotificationType.EMAIL_SENT.value,
            title="Confirmation Email Sent",
            description=f"Email delivered to {recipient}.",
            related_lead_id=lead.id if lead else None,
            related_conversation_id=conv_id,
            related_appointment_id=appt.id if appt else None,
            related_approval_id=approval.id if approval else None,
        )
        self.db.flush()
        return message, approval

    def reject_booking_approval(
        self, approval: Approval, reviewer: User, reason: str | None = None
    ) -> Appointment | None:
        if reviewer.role not in {UserRole.ADMIN.value, UserRole.MANAGER.value}:
            raise ForbiddenException("Only Admins or Managers can reject booking approvals")
        approval.status = ApprovalStatus.REJECTED.value
        approval.reviewed_by = reviewer.id
        approval.reviewed_at = datetime.now(timezone.utc)
        approval.decision_reason = reason or "Rejected by reviewer"

        appt_id_raw = (approval.metadata_json or {}).get("appointment_id")
        if not appt_id_raw:
            return None
        appt = self.get_appointment(reviewer.workspace_id, uuid.UUID(str(appt_id_raw)))
        if appt.status != AppointmentStatus.BOOKED.value:
            appt.status = AppointmentStatus.AWAITING_SLOT_SELECTION.value
        for slot in appt.slots:
            if slot.availability_status == SlotAvailabilityStatus.SELECTED.value:
                slot.availability_status = SlotAvailabilityStatus.AVAILABLE.value
                slot.selected = False
        record_audit_log(
            self.db,
            workspace_id=appt.workspace_id,
            actor_id=reviewer.id,
            actor_label=reviewer.full_name,
            action="appointment_booking_rejected",
            entity_type="appointment",
            entity_id=str(appt.id),
            new_value={"reason": approval.decision_reason},
        )
        self.db.flush()
        return appt

    def reject_email_approval(
        self, approval: Approval, reviewer: User, reason: str | None = None
    ) -> None:
        if reviewer.role not in {UserRole.ADMIN.value, UserRole.MANAGER.value}:
            raise ForbiddenException("Only Admins or Managers can reject email approvals")
        approval.status = ApprovalStatus.REJECTED.value
        approval.reviewed_by = reviewer.id
        approval.reviewed_at = datetime.now(timezone.utc)
        approval.decision_reason = reason or "Email draft rejected; not sent."

        msg_id_raw = (approval.metadata_json or {}).get("message_id")
        if msg_id_raw:
            msg = self.db.scalar(select(Message).where(Message.id == uuid.UUID(str(msg_id_raw))))
            if msg and msg.delivery_status == "pending_approval":
                msg.delivery_status = "draft"
        record_audit_log(
            self.db,
            workspace_id=approval.workspace_id,
            actor_id=reviewer.id,
            actor_label=reviewer.full_name,
            action="email_approval_rejected",
            entity_type="approval",
            entity_id=str(approval.id),
            new_value={"reason": approval.decision_reason},
        )
        self.db.flush()

    def initiate_reschedule(
        self,
        existing: Appointment,
        *,
        preferred_date: str | None = None,
        date_expression: str | None = None,
        start_hhmm: str | None = None,
        end_hhmm: str | None = None,
        timezone_name: str | None = None,
        duration_minutes: int | None = None,
        reason: str | None = None,
        actor: User | None = None,
    ) -> tuple[Appointment, Approval | None, str | None]:
        ws_settings = get_workspace_settings(self.db, existing.workspace_id)
        eff_tz = timezone_name or existing.timezone or ws_settings.get("scheduling", {}).get("workspaceTimezone") or "UTC"
        new_appt = Appointment(
            workspace_id=existing.workspace_id,
            lead_id=existing.lead_id,
            conversation_id=existing.conversation_id,
            calendar_integration_id=existing.calendar_integration_id,
            calendar_id=existing.calendar_id,
            title=existing.title,
            description=reason or existing.description,
            customer_email=existing.customer_email,
            timezone=eff_tz,
            duration_minutes=duration_minutes or existing.duration_minutes,
            requested_date=preferred_date,
            date_expression=date_expression,
            requested_start_time=start_hhmm,
            requested_end_time=end_hhmm,
            status=AppointmentStatus.RESCHEDULE_REQUESTED.value,
            rescheduled_from_id=existing.id,
            created_by=actor.id if actor else None,
        )
        self.db.add(new_appt)
        self.db.flush()

        create_notification(
            self.db,
            workspace_id=existing.workspace_id,
            notification_type=NotificationType.RESCHEDULE_REQUESTED.value,
            title=f"Reschedule Requested: {existing.lead.name if existing.lead else existing.title}",
            description=reason or "Customer requested a new meeting time; original meeting preserved until confirmed.",
            related_lead_id=existing.lead_id,
            related_conversation_id=existing.conversation_id,
            related_appointment_id=new_appt.id,
        )
        record_activity(
            self.db,
            workspace_id=existing.workspace_id,
            lead_id=existing.lead_id,
            user_id=actor.id if actor else None,
            actor="Human" if actor else "AI",
            event_type="reschedule_requested",
            event_label="Appointment Reschedule Requested",
            description=f"Preserving original booking until rescheduled slot is approved.",
            metadata={"old_appointment_id": str(existing.id), "new_appointment_id": str(new_appt.id)},
        )
        return self.search_and_propose_slots(
            new_appt,
            preferred_date=preferred_date,
            date_expression=date_expression,
            start_hhmm=start_hhmm,
            end_hhmm=end_hhmm,
            timezone_name=eff_tz,
            duration_minutes=duration_minutes or existing.duration_minutes,
            actor=actor,
        )

    def cancel_appointment(
        self,
        appt: Appointment,
        *,
        reason: str,
        actor: User | None = None,
    ) -> Appointment:
        if appt.status == AppointmentStatus.CANCELLED.value:
            return appt

        if appt.calendar_event_id and appt.calendar_id:
            try:
                self.calendar_service.delete_event(
                    appt.workspace_id,
                    calendar_id=appt.calendar_id,
                    event_id=appt.calendar_event_id,
                )
            except (CalendarAPIError, AppException) as exc:
                appt.last_error = getattr(exc, "message", str(exc))

        appt.status = AppointmentStatus.CANCELLED.value
        appt.cancellation_reason = reason

        # Cancel pending approvals & unsent confirmation email drafts
        for appr_id in (appt.booking_approval_id, appt.email_approval_id):
            if appr_id:
                appr = self.db.scalar(select(Approval).where(Approval.id == appr_id))
                if appr and appr.status in {
                    ApprovalStatus.PENDING.value,
                    ApprovalStatus.NEEDS_INFORMATION.value,
                }:
                    appr.status = ApprovalStatus.CANCELLED.value
                    appr.decision_reason = f"Appointment cancelled: {reason}"

        if appt.confirmation_message_id:
            msg = self.db.scalar(select(Message).where(Message.id == appt.confirmation_message_id))
            if msg and msg.delivery_status in {"draft", "pending_approval"}:
                msg.delivery_status = "cancelled"

        for slot in appt.slots:
            if slot.availability_status != SlotAvailabilityStatus.EXPIRED.value:
                slot.availability_status = SlotAvailabilityStatus.EXPIRED.value
                slot.selected = False

        record_activity(
            self.db,
            workspace_id=appt.workspace_id,
            lead_id=appt.lead_id,
            user_id=actor.id if actor else None,
            actor="Human" if actor else "System",
            event_type="appointment_cancelled",
            event_label="Appointment Cancelled",
            description=reason,
            metadata={"appointment_id": str(appt.id), "calendar_event_id": appt.calendar_event_id},
        )
        record_audit_log(
            self.db,
            workspace_id=appt.workspace_id,
            actor_id=actor.id if actor else None,
            actor_label=actor.full_name if actor else "System",
            action="appointment_cancelled",
            entity_type="appointment",
            entity_id=str(appt.id),
            new_value={"status": "cancelled", "reason": reason},
        )
        create_notification(
            self.db,
            workspace_id=appt.workspace_id,
            notification_type=NotificationType.APPOINTMENT_CANCELLED.value,
            title=f"Appointment Cancelled: {appt.title}",
            description=reason,
            related_lead_id=appt.lead_id,
            related_conversation_id=appt.conversation_id,
            related_appointment_id=appt.id,
        )
        self.db.flush()
        return self.get_appointment(appt.workspace_id, appt.id)
