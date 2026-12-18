from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from app.core.security import decrypt_secret, encrypt_secret
from app.schemas.scheduling import AppointmentRequest
from app.services.scheduling_rules import (
    compute_available_slots,
    compute_window_bounds,
    resolve_date_expression,
)


def test_ambiguous_past_and_valid_date_resolution():
    now_utc = datetime(2026, 12, 18, 6, 0, tzinfo=timezone.utc)

    # Bare weekday is ambiguous
    amb = resolve_date_expression(
        preferred_date=None,
        date_expression="Saturday",
        tz_name="Asia/Kolkata",
        now_utc=now_utc,
    )
    assert amb.valid is False
    assert amb.ambiguous is True

    # "next weekend" is ambiguous
    wknd = resolve_date_expression(
        preferred_date=None,
        date_expression="next weekend",
        tz_name="Asia/Kolkata",
        now_utc=now_utc,
    )
    assert wknd.valid is False
    assert wknd.ambiguous is True

    # Past date rejected
    past = resolve_date_expression(
        preferred_date="2026-12-10",
        date_expression=None,
        tz_name="Asia/Kolkata",
        now_utc=now_utc,
    )
    assert past.valid is False
    assert past.is_past is True

    # Invalid calendar date rejected
    bad = resolve_date_expression(
        preferred_date="2026-02-30",
        date_expression=None,
        tz_name="Asia/Kolkata",
        now_utc=now_utc,
    )
    assert bad.valid is False

    # Valid explicit date accepted
    ok = resolve_date_expression(
        preferred_date="2026-12-19",
        date_expression=None,
        tz_name="Asia/Kolkata",
        now_utc=now_utc,
    )
    assert ok.valid is True
    assert ok.resolved_date == date(2026, 12, 19)


def test_dst_nonexistent_and_ambiguous_times_detected():
    # Spring forward in America/New_York: 2026-03-08 02:30 does not exist
    _, _, err_spring = compute_window_bounds(
        target_date=date(2026, 3, 8),
        start_hhmm="02:30",
        end_hhmm="04:00",
        tz_name="America/New_York",
    )
    assert err_spring is not None and "daylight saving" in err_spring.lower()

    # Fall back in America/New_York: 2026-11-01 01:30 occurs twice
    _, _, err_fall = compute_window_bounds(
        target_date=date(2026, 11, 1),
        start_hhmm="01:30",
        end_hhmm="03:00",
        tz_name="America/New_York",
    )
    assert err_fall is not None and "daylight saving" in err_fall.lower()

    # Crossing midnight rejected for clarification
    _, _, err_midnight = compute_window_bounds(
        target_date=date(2026, 12, 19),
        start_hhmm="22:00",
        end_hhmm="02:00",
        tz_name="Asia/Kolkata",
    )
    assert err_midnight is not None and "midnight" in err_midnight.lower()


def test_slot_generation_respects_busy_buffers_working_hours_and_weekends():
    tz = ZoneInfo("Asia/Kolkata")
    target_d = date(2026, 12, 19)  # Saturday
    win_start = datetime(2026, 12, 19, 9, 0, tzinfo=tz)
    win_end = datetime(2026, 12, 19, 17, 0, tzinfo=tz)
    now_utc = datetime(2026, 12, 18, 6, 0, tzinfo=timezone.utc)

    # Disallowed when allowWeekendBooking is False
    slots_disallowed, reason = compute_available_slots(
        window_start=win_start,
        window_end=win_end,
        timezone_name="Asia/Kolkata",
        duration_minutes=60,
        busy_intervals=[],
        scheduling_rules={
            "workingDays": ["monday", "tuesday", "wednesday", "thursday", "friday"],
            "workingHoursStart": "09:00",
            "workingHoursEnd": "18:00",
            "allowWeekendBooking": False,
        },
        now_utc=now_utc,
    )
    assert slots_disallowed == []
    assert reason is not None

    # Allowed when allowWeekendBooking is True; busy 10:00-11:00 and 12:00-13:00 with 15-min buffers
    busy = [
        (datetime(2026, 12, 19, 10, 0, tzinfo=tz), datetime(2026, 12, 19, 11, 0, tzinfo=tz)),
        (datetime(2026, 12, 19, 12, 0, tzinfo=tz), datetime(2026, 12, 19, 13, 0, tzinfo=tz)),
    ]
    slots, err = compute_available_slots(
        window_start=win_start,
        window_end=win_end,
        timezone_name="Asia/Kolkata",
        duration_minutes=60,
        busy_intervals=busy,
        scheduling_rules={
            "workingDays": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"],
            "workingHoursStart": "09:00",
            "workingHoursEnd": "17:00",
            "allowWeekendBooking": True,
            "bufferBeforeMinutes": 15,
            "bufferAfterMinutes": 15,
            "minAdvanceNoticeMinutes": 60,
            "maxAdvanceBookingDays": 30,
            "maxSlotsToDisplay": 6,
        },
        now_utc=now_utc,
    )
    assert err is None
    assert len(slots) >= 2
    # 09:00-10:00 overlaps 10:00 minus 15m buffer (09:45), so first open slot starts at 11:15
    first_local = slots[0][0].astimezone(tz)
    assert (first_local.hour, first_local.minute) == (11, 15) or first_local >= datetime(
        2026, 12, 19, 13, 15, tzinfo=tz
    )


def test_secret_encryption_roundtrip_and_schema_validation():
    secret = "ya29.sample-oauth-token-value"
    enc = encrypt_secret(secret)
    assert enc != secret
    assert decrypt_secret(enc) == secret

    req = AppointmentRequest(
        intent="schedule_meeting",
        preferred_date="2026-12-19",
        preferred_start_time="09:00",
        preferred_end_time="17:00",
        timezone="Asia/Kolkata",
        meeting_duration_minutes=60,
        confidence=0.92,
    )
    assert req.intent == "schedule_meeting"
    assert req.meeting_duration_minutes == 60
