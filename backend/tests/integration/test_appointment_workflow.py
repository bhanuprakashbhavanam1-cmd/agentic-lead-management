import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, ForbiddenException
from app.core.security import hash_password
from app.domain.enums import AppointmentStatus, ApprovalStatus, ApprovalType, LeadSource, LeadStatus, UserRole
from app.integrations.base import AdapterDispatchResult
from app.models.appointment import Appointment
from app.models.approval import Approval
from app.models.checkpoint import LangGraphCheckpoint
from app.models.conversation import Conversation
from app.models.integration import WorkspaceSettings
from app.models.message import Message
from app.models.notification import Notification
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.approval import ApprovalDecisionRequest
from app.schemas.lead import LeadCreate
from app.services.appointment_service import AppointmentService
from app.services.approval_service import ApprovalService
from app.services.lead_service import LeadService
from app.services.notification_service import DEFAULT_WORKSPACE_SETTINGS
from app.services.qualification_service import QualificationService
from app.services.scheduling_workflow_service import SchedulingWorkflowService
from tests.conftest import MockSuccessAIProvider


class FakeCalendarService:
    def __init__(self, *, busy_on_recheck: bool = False):
        self.busy_on_recheck = busy_on_recheck
        self.freebusy_calls = 0
        self.created_events: list[dict] = []
        self.deleted_events: list[str] = []

    def resolve_calendar_id(self, workspace_id: uuid.UUID) -> str:
        return "primary"

    def check_free_busy(
        self,
        workspace_id: uuid.UUID,
        *,
        time_min: datetime,
        time_max: datetime,
        timezone_name: str,
        calendar_id: str | None = None,
    ):
        self.freebusy_calls += 1
        tz = ZoneInfo(timezone_name)
        if self.freebusy_calls > 1 and self.busy_on_recheck:
            return [(time_min, time_max)], "primary", None
        # Return busy block 10:00-11:00 on target date
        d = time_min.astimezone(tz).date()
        busy = [(datetime(d.year, d.month, d.day, 10, 0, tzinfo=tz), datetime(d.year, d.month, d.day, 11, 0, tzinfo=tz))]
        return busy, "primary", None

    def create_event_with_meet(self, workspace_id: uuid.UUID, **kwargs):
        self.created_events.append(kwargs)
        return {
            "event_id": f"gcal-evt-{len(self.created_events)}",
            "status": "confirmed",
            "html_link": "https://calendar.google.com/event?eid=test",
            "meeting_url": f"https://meet.google.com/abc-defg-{len(self.created_events):03d}",
            "conference_status": "success",
        }

    def get_event(self, workspace_id: uuid.UUID, *, calendar_id: str, event_id: str):
        return {
            "event_id": event_id,
            "status": "confirmed",
            "meeting_url": "https://meet.google.com/abc-defg-001",
            "conference_status": "success",
        }

    def delete_event(self, workspace_id: uuid.UUID, *, calendar_id: str, event_id: str) -> bool:
        self.deleted_events.append(event_id)
        return True


class FakeEmailAdapter:
    def __init__(self, *, succeed: bool = True):
        self.succeed = succeed
        self.sent: list[dict] = []

    @staticmethod
    def is_valid_email(address: str | None) -> bool:
        return bool(address and "@" in address and "." in address)

    def send_email(self, recipient: str | None, subject: str, body: str, *, idempotency_key: str | None = None):
        if not self.succeed:
            return AdapterDispatchResult(
                dispatched=False,
                status="failed",
                reason="Simulated SMTP outage",
            )
        self.sent.append(
            {
                "recipient": recipient,
                "subject": subject,
                "body": body,
                "idempotency_key": idempotency_key,
            }
        )
        return AdapterDispatchResult(
            dispatched=True,
            status="sent",
            external_id=f"msg-ext-{len(self.sent)}",
        )


def _setup_workspace_with_lead(db: Session):
    repo = UserRepository(db)
    ws = repo.create_workspace("Test Workspace", "test-workspace")
    ws_settings = {
        **DEFAULT_WORKSPACE_SETTINGS,
        "scheduling": {
            **DEFAULT_WORKSPACE_SETTINGS["scheduling"],
            "workspaceTimezone": None,
            "defaultDurationMinutes": None,
            "allowWeekendBooking": True,
            "workingDays": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"],
            "bufferBeforeMinutes": 0,
            "bufferAfterMinutes": 0,
            "minAdvanceNoticeMinutes": 0,
        },
    }
    db.add(WorkspaceSettings(workspace_id=ws.id, settings_json=ws_settings))
    admin = repo.create_user(
        workspace_id=ws.id,
        full_name="Workspace Admin",
        email="admin@example.com",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.ADMIN.value,
    )
    agent = repo.create_user(
        workspace_id=ws.id,
        full_name="Sales Agent",
        email="agent@example.com",
        password_hash=hash_password("AgentPass123!"),
        role=UserRole.SALES_AGENT.value,
    )
    lead, wf, _ = LeadService(db).create_lead(
        workspace_id=ws.id,
        payload=LeadCreate(
            name="Prospect One",
            email="prospect@example.com",
            company="Prospect Corp",
            source=LeadSource.WEBSITE,
            requirement="Custom CRM with automated sales workflows and AI lead scoring.",
            budget="$45,000",
            timeline="3-4 weeks",
        ),
        actor=admin,
        owner_id=admin.id,
    )
    QualificationService(db, provider=MockSuccessAIProvider()).qualify_lead(
        lead, workflow_execution=wf
    )
    convs = ConversationRepository(db).get_by_lead_id(ws.id, lead.id)
    db.commit()
    return ws, admin, agent, lead, convs[0]


def test_end_to_end_scheduling_clarification_booking_and_email_approval(db_session: Session, monkeypatch):
    import app.agents.scheduling_graph as sg_mod
    from sqlalchemy.orm import sessionmaker

    # Route persistent checkpointer to the test in-memory SQLite engine
    TestSessionFactory = sessionmaker(bind=db_session.get_bind(), autoflush=False, autocommit=False, class_=Session)
    monkeypatch.setattr(sg_mod, "SessionLocal", TestSessionFactory)

    ws, admin, agent, lead, conv = _setup_workspace_with_lead(db_session)
    fake_cal = FakeCalendarService()
    fake_email = FakeEmailAdapter()

    # Step 1: Non-scheduling message must NOT create an appointment
    wf_svc = SchedulingWorkflowService(
        db_session,
        provider=MockSuccessAIProvider(fail=True),
        calendar_service=fake_cal,  # type: ignore[arg-type]
    )
    res_unrelated = wf_svc.process_customer_message(
        conversation=conv,
        message_text="What tech stack do you usually recommend for SaaS portals?",
        actor=admin,
    )
    assert res_unrelated["triggered"] is False
    assert db_session.scalar(select(func.count()).select_from(Appointment)) == 0

    # Step 2: Ambiguous Saturday message triggers clarification draft & saves appointment without booking
    res_ambiguous = wf_svc.process_customer_message(
        conversation=conv,
        message_text="Saturday works for me. I am available anytime between 9:00 AM and 5:00 PM. Please schedule a meeting.",
        actor=admin,
    )
    assert res_ambiguous["triggered"] is True
    assert res_ambiguous["status"] == AppointmentStatus.NEEDS_CLARIFICATION.value
    assert "preferred_date" in res_ambiguous["missing_fields"]
    assert len(fake_cal.created_events) == 0

    # Step 3: Customer clarifies exact future date, timezone, and duration -> FreeBusy checked, slots + booking approval created
    future_sat = (datetime.now(timezone.utc) + timedelta(days=10)).date().isoformat()
    res_clear = wf_svc.process_customer_message(
        conversation=conv,
        message_text=f"{future_sat} between 9:00 AM and 5:00 PM Asia/Kolkata for 60 minutes works great.",
        actor=admin,
    )
    assert res_clear["status"] == AppointmentStatus.AWAITING_BOOKING_APPROVAL.value
    assert res_clear["slots_count"] >= 2
    appt_id = uuid.UUID(res_clear["appointment_id"])
    booking_appr_id = uuid.UUID(res_clear["approval_id"])
    appt_svc = AppointmentService(
        db_session,
        calendar_service=fake_cal,  # type: ignore[arg-type]
        email_adapter=fake_email,  # type: ignore[arg-type]
    )
    appt = appt_svc.get_appointment(ws.id, appt_id)
    assert appt.booking_approval_id == booking_appr_id

    # Step 4: Selecting a slot does NOT book it externally
    chosen_slot = appt.slots[0]
    appt_svc.select_slot(ws.id, appt.id, chosen_slot.id, admin)
    assert len(fake_cal.created_events) == 0

    # Step 5: Unauthorized sales_agent cannot approve booking (403)
    booking_appr = db_session.scalar(select(Approval).where(Approval.id == booking_appr_id))
    assert booking_appr is not None
    with pytest.raises(ForbiddenException):
        appt_svc.approve_and_book(booking_appr, agent, selected_slot_id=chosen_slot.id)

    # Step 6: Admin approves slot -> rechecks FreeBusy, books Google Calendar + Meet, creates confirmation email + email_send approval
    booked_appt = appt_svc.approve_and_book(booking_appr, admin, selected_slot_id=chosen_slot.id)
    assert booked_appt.status == AppointmentStatus.BOOKED.value
    assert booked_appt.calendar_event_id == "gcal-evt-1"
    assert booked_appt.meeting_url == "https://meet.google.com/abc-defg-001"
    assert booked_appt.lead.status == LeadStatus.MEETING_BOOKED.value
    assert booked_appt.email_approval_id is not None
    assert len(fake_email.sent) == 0  # Email NEVER auto-sent before human approval!

    # Step 7: Double booking approval attempt prevented (409)
    with pytest.raises(AppException) as dup_err:
        appt_svc.approve_and_book(booking_appr, admin, selected_slot_id=chosen_slot.id)
    assert dup_err.value.status_code == 409

    # Step 8: Admin approves & sends confirmation email -> EmailAdapter delivers once; retry blocked
    email_appr = db_session.scalar(select(Approval).where(Approval.id == booked_appt.email_approval_id))
    assert email_appr is not None
    assert email_appr.approval_type == ApprovalType.EMAIL_SEND.value
    sent_msg, decided_email_appr = appt_svc.approve_and_send_email(
        reviewer=admin,
        approval=email_appr,
    )
    assert len(fake_email.sent) == 1
    assert fake_email.sent[0]["recipient"] == "prospect@example.com"
    assert booked_appt.meeting_url in fake_email.sent[0]["body"]
    assert sent_msg is not None and sent_msg.delivery_status == "sent"
    assert decided_email_appr is not None and decided_email_appr.status == ApprovalStatus.APPROVED.value

    with pytest.raises(AppException) as dup_email:
        appt_svc.approve_and_send_email(reviewer=admin, approval=email_appr)
    assert dup_email.value.status_code == 409

    # Step 9: Persistent LangGraph checkpoints & notifications persisted
    assert db_session.scalar(select(func.count()).select_from(LangGraphCheckpoint)) >= 1
    assert db_session.scalar(select(func.count()).select_from(Notification)) >= 4


def test_stale_slot_conflict_expired_approval_reschedule_and_cancel(db_session: Session):
    ws, admin, _, lead, conv = _setup_workspace_with_lead(db_session)

    # Stale slot conflict: first FreeBusy succeeds, recheck turns busy -> booking rejected!
    conflict_cal = FakeCalendarService(busy_on_recheck=True)
    appt_svc = AppointmentService(
        db_session,
        calendar_service=conflict_cal,  # type: ignore[arg-type]
        email_adapter=FakeEmailAdapter(),  # type: ignore[arg-type]
    )
    future_date = (datetime.now(timezone.utc) + timedelta(days=5)).date().isoformat()
    appt = Appointment(
        workspace_id=ws.id,
        lead_id=lead.id,
        conversation_id=conv.id,
        title="Consultation",
        customer_email=lead.email,
        timezone="Asia/Kolkata",
        duration_minutes=60,
        requested_date=future_date,
        requested_start_time="09:00",
        requested_end_time="17:00",
    )
    db_session.add(appt)
    db_session.flush()

    appt, appr, err = appt_svc.search_and_propose_slots(appt, actor=admin)
    assert err is None and appr is not None
    with pytest.raises(AppException) as conflict_exc:
        appt_svc.approve_and_book(appr, admin, selected_slot_id=appt.slots[0].id)
    assert conflict_exc.value.code == "slot_no_longer_available"
    assert len(conflict_cal.created_events) == 0

    # Expired approval rejected
    appr.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    with pytest.raises(AppException) as exp_exc:
        appt_svc.approve_and_book(appr, admin, selected_slot_id=appt.slots[1].id)
    assert exp_exc.value.code == "approval_expired"

    # Successful booking followed by reschedule & cancel
    good_cal = FakeCalendarService(busy_on_recheck=False)
    good_email = FakeEmailAdapter()
    svc2 = AppointmentService(db_session, calendar_service=good_cal, email_adapter=good_email)  # type: ignore[arg-type]
    appt2, appr2, _ = svc2.search_and_propose_slots(appt, actor=admin)
    assert appr2 is not None
    booked = svc2.approve_and_book(appr2, admin, selected_slot_id=appt2.slots[0].id)
    assert booked.status == AppointmentStatus.BOOKED.value

    # Reschedule preserves booked appointment until new slot approved
    resched_date = (datetime.now(timezone.utc) + timedelta(days=7)).date().isoformat()
    new_appt, new_appr, _ = svc2.initiate_reschedule(
        booked,
        preferred_date=resched_date,
        start_hhmm="09:00",
        end_hhmm="17:00",
        timezone_name="Asia/Kolkata",
        duration_minutes=60,
        actor=admin,
    )
    assert booked.status == AppointmentStatus.BOOKED.value
    assert new_appr is not None
    new_booked = svc2.approve_and_book(new_appr, admin, selected_slot_id=new_appt.slots[0].id)
    assert new_booked.status == AppointmentStatus.BOOKED.value
    assert booked.calendar_event_id in good_cal.deleted_events

    # Cancel cancels Google event, email approval, and blocks sending
    cancelled = svc2.cancel_appointment(new_booked, reason="Customer cancelled", actor=admin)
    assert cancelled.status == AppointmentStatus.CANCELLED.value
    assert new_booked.calendar_event_id in good_cal.deleted_events
    email_appr = db_session.scalar(select(Approval).where(Approval.id == cancelled.email_approval_id))
    assert email_appr is not None and email_appr.status == ApprovalStatus.CANCELLED.value


def test_google_calendar_adapter_freebusy_errors_and_token_refresh(monkeypatch):
    import httpx
    from app.core.config import get_settings
    from app.integrations.calendar.adapter import CalendarAPIError, GoogleCalendarAdapter

    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "test-client-id")
    monkeypatch.setattr(settings, "google_client_secret", "test-client-secret")

    def handler(request: httpx.Request) -> httpx.Response:
        if "oauth2.googleapis.com/token" in str(request.url):
            return httpx.Response(200, json={"access_token": "ya29.mock", "expires_in": 3600})
        if "/freeBusy" in str(request.url):
            return httpx.Response(
                200,
                json={"calendars": {"primary": {"errors": [{"domain": "calendar", "reason": "notFound"}]}}},
            )
        if "/events" in str(request.url) and request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "id": "evt-mock-1",
                    "status": "confirmed",
                    "hangoutLink": "https://meet.google.com/xyz-abcd-efg",
                    "conferenceData": {"createRequest": {"status": {"statusCode": "success"}}},
                },
            )
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = GoogleCalendarAdapter(http_client=client)

    tok = adapter.refresh_access_token("1//mock-refresh")
    assert tok["access_token"] == "ya29.mock"

    # Partial FreeBusy errors must raise CalendarAPIError, never return empty busy list
    with pytest.raises(CalendarAPIError):
        adapter.query_free_busy(
            "ya29.mock",
            calendar_id="primary",
            time_min=datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc),
            time_max=datetime(2026, 12, 19, 17, 0, tzinfo=timezone.utc),
            timezone_name="UTC",
        )

    ev = adapter.create_event_with_meet(
        "ya29.mock",
        calendar_id="primary",
        title="Discovery",
        description="Test",
        start_time=datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc),
        timezone_name="UTC",
        attendees=["prospect@example.com"],
        request_id="req-123",
    )
    assert ev["event_id"] == "evt-mock-1"
    assert ev["meeting_url"] == "https://meet.google.com/xyz-abcd-efg"


def test_email_adapter_validation_and_resend_mock(monkeypatch):
    import httpx
    from app.core.config import get_settings
    from app.integrations.email.adapter import EmailAdapter

    settings = get_settings()
    monkeypatch.setattr(settings, "email_provider", "resend")
    monkeypatch.setattr(settings, "email_from_address", "noreply@example.com")
    monkeypatch.setattr(settings, "resend_api_key", "re_mock_key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "re_msg_1"})

    adapter = EmailAdapter(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    bad = adapter.send_email("not-an-email", "Hi", "Body")
    assert bad.dispatched is False and bad.status == "invalid_recipient"

    ok = adapter.send_email("prospect@example.com", "Confirmed", "Meet link", idempotency_key="idem-1")
    assert ok.dispatched is True and ok.external_id == "re_msg_1"

