from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

WEEKDAY_NAMES = [
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
]


@dataclass
class DateResolutionResult:
    valid: bool
    resolved_date: date | None = None
    ambiguous: bool = False
    is_past: bool = False
    clarification_reason: str | None = None


def validate_timezone_name(tz_name: str | None) -> ZoneInfo | None:
    if not tz_name or not tz_name.strip():
        return None
    try:
        return ZoneInfo(tz_name.strip())
    except ZoneInfoNotFoundError:
        return None


def parse_time_hhmm(value: str | None) -> time | None:
    if not value or not isinstance(value, str):
        return None
    parts = value.strip().split(":")
    if len(parts) != 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
        return time(hour=hour, minute=minute)
    except ValueError:
        return None


def localize_with_dst_check(
    target_date: date, target_time: time, tz: ZoneInfo
) -> tuple[datetime | None, str | None]:
    """
    Attach timezone to a naive local date/time and detect DST nonexistent or ambiguous times.
    """
    naive = datetime.combine(target_date, target_time)
    dt_fold0 = naive.replace(tzinfo=tz, fold=0)
    dt_fold1 = naive.replace(tzinfo=tz, fold=1)

    # Nonexistent time check (spring forward gap): converting to UTC and back shifts local wall time
    roundtrip0 = dt_fold0.astimezone(timezone.utc).astimezone(tz)
    if (roundtrip0.hour, roundtrip0.minute) != (target_time.hour, target_time.minute):
        return None, (
            f"The requested local time {target_time.strftime('%H:%M')} does not exist on "
            f"{target_date.isoformat()} in timezone {tz.key} due to a daylight saving transition."
        )

    # Ambiguous time check (fall back overlap): fold=0 and fold=1 map to different UTC instants
    if dt_fold0.utcoffset() != dt_fold1.utcoffset():
        return None, (
            f"The requested local time {target_time.strftime('%H:%M')} on {target_date.isoformat()} "
            f"occurs twice in timezone {tz.key} due to a daylight saving transition; please clarify."
        )

    return dt_fold0, None


def resolve_date_expression(
    *,
    preferred_date: str | None,
    date_expression: str | None,
    tz_name: str,
    now_utc: datetime | None = None,
) -> DateResolutionResult:
    tz = validate_timezone_name(tz_name)
    if tz is None:
        return DateResolutionResult(
            valid=False,
            clarification_reason=f"Invalid or unconfigured timezone '{tz_name}'.",
        )
    now_local = (now_utc or datetime.now(timezone.utc)).astimezone(tz)
    today = now_local.date()

    if preferred_date:
        try:
            parsed = date.fromisoformat(preferred_date.strip())
        except ValueError:
            return DateResolutionResult(
                valid=False,
                clarification_reason=f"'{preferred_date}' is not a valid calendar date (YYYY-MM-DD).",
            )
        if parsed < today:
            return DateResolutionResult(
                valid=False,
                is_past=True,
                clarification_reason=(
                    f"The requested date {parsed.isoformat()} is in the past; please provide an upcoming date."
                ),
            )
        return DateResolutionResult(valid=True, resolved_date=parsed)

    expr = (date_expression or "").strip().lower()
    if not expr:
        return DateResolutionResult(
            valid=False,
            ambiguous=True,
            clarification_reason="Please confirm your preferred appointment date.",
        )

    if expr == "today":
        return DateResolutionResult(valid=True, resolved_date=today)
    if expr == "tomorrow":
        return DateResolutionResult(valid=True, resolved_date=today + timedelta(days=1))

    # Ambiguous phrases per specification: bare weekday names ("Saturday") or "next weekend"
    if "weekend" in expr:
        return DateResolutionResult(
            valid=False,
            ambiguous=True,
            clarification_reason="Could you confirm the specific date (Saturday or Sunday) you prefer?",
        )

    for idx, day_name in enumerate(WEEKDAY_NAMES):
        if expr == day_name:
            return DateResolutionResult(
                valid=False,
                ambiguous=True,
                clarification_reason=f"Could you confirm which {day_name.capitalize()} (exact date) you would prefer?",
            )
        if expr == f"this {day_name}":
            days_ahead = (idx - today.weekday()) % 7
            return DateResolutionResult(valid=True, resolved_date=today + timedelta(days=days_ahead))
        if expr == f"next {day_name}":
            days_ahead = (idx - today.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            return DateResolutionResult(valid=True, resolved_date=today + timedelta(days=days_ahead))

    return DateResolutionResult(
        valid=False,
        ambiguous=True,
        clarification_reason=f"Could you confirm the exact calendar date you mean by '{date_expression}'?",
    )


def compute_window_bounds(
    *,
    target_date: date,
    start_hhmm: str,
    end_hhmm: str,
    tz_name: str,
) -> tuple[datetime | None, datetime | None, str | None]:
    tz = validate_timezone_name(tz_name)
    if tz is None:
        return None, None, f"Invalid timezone '{tz_name}'"

    start_t = parse_time_hhmm(start_hhmm)
    end_t = parse_time_hhmm(end_hhmm)
    if start_t is None or end_t is None:
        return None, None, "Could not parse start/end time; please specify HH:MM with AM/PM."

    start_dt, err1 = localize_with_dst_check(target_date, start_t, tz)
    if err1 or start_dt is None:
        return None, None, err1

    end_date = target_date + timedelta(days=1) if end_t <= start_t else target_date
    if end_t <= start_t:
        return (
            None,
            None,
            f"The requested time range ({start_hhmm} to {end_hhmm}) crosses midnight or ends before it starts; please clarify the exact date and time window.",
        )

    end_dt, err2 = localize_with_dst_check(end_date, end_t, tz)
    if err2 or end_dt is None:
        return None, None, err2

    return start_dt, end_dt, None


def compute_available_slots(
    *,
    window_start: datetime,
    window_end: datetime,
    timezone_name: str,
    duration_minutes: int,
    busy_intervals: list[tuple[datetime, datetime]],
    scheduling_rules: dict[str, Any],
    now_utc: datetime | None = None,
) -> tuple[list[tuple[datetime, datetime]], str | None]:
    """
    Generate non-overlapping available meeting slots respecting:
    - Working days and weekend policy
    - Working hours (clipped to workspace working hours)
    - Buffer before & buffer after busy intervals
    - Min advance notice & max advance booking window
    - Max slots limit
    """
    tz = validate_timezone_name(timezone_name)
    if tz is None:
        return [], f"Invalid timezone '{timezone_name}'"

    min_dur = int(scheduling_rules.get("minDurationMinutes") or 15)
    max_dur = int(scheduling_rules.get("maxDurationMinutes") or 120)
    if duration_minutes < min_dur or duration_minutes > max_dur:
        return [], (
            f"Requested meeting duration ({duration_minutes} min) is outside the allowed "
            f"range ({min_dur}-{max_dur} min)."
        )

    local_start = window_start.astimezone(tz)
    local_end = window_end.astimezone(tz)
    if (local_end - local_start).total_seconds() < duration_minutes * 60:
        return [], "Requested availability window is shorter than the meeting duration."

    day_name = WEEKDAY_NAMES[local_start.weekday()]
    working_days = [str(d).lower() for d in (scheduling_rules.get("workingDays") or [])]
    allow_weekends = bool(scheduling_rules.get("allowWeekendBooking", False))
    is_weekend = local_start.weekday() >= 5

    if is_weekend and not allow_weekends:
        return [], "Weekend bookings are disabled in workspace scheduling rules."
    if working_days and day_name not in working_days and not (is_weekend and allow_weekends):
        return [], f"{day_name.capitalize()} is outside configured working days."

    work_start_t = parse_time_hhmm(scheduling_rules.get("workingHoursStart") or "09:00") or time(9, 0)
    work_end_t = parse_time_hhmm(scheduling_rules.get("workingHoursEnd") or "18:00") or time(18, 0)
    work_start_dt = datetime.combine(local_start.date(), work_start_t, tzinfo=tz)
    work_end_dt = datetime.combine(local_start.date(), work_end_t, tzinfo=tz)

    effective_start = max(local_start, work_start_dt)
    effective_end = min(local_end, work_end_dt)

    now = (now_utc or datetime.now(timezone.utc)).astimezone(tz)
    min_notice = timedelta(minutes=int(scheduling_rules.get("minAdvanceNoticeMinutes") or 0))
    max_window = timedelta(days=int(scheduling_rules.get("maxAdvanceBookingDays") or 365))

    earliest_allowed = now + min_notice
    latest_allowed = now + max_window
    if effective_start < earliest_allowed:
        effective_start = earliest_allowed
    if effective_end > latest_allowed:
        effective_end = latest_allowed

    if (effective_end - effective_start).total_seconds() < duration_minutes * 60:
        return [], "No portion of the requested window satisfies working hours and advance-notice rules."

    # Normalize & expand busy intervals by buffer_before / buffer_after
    buf_before = timedelta(minutes=int(scheduling_rules.get("bufferBeforeMinutes") or 0))
    buf_after = timedelta(minutes=int(scheduling_rules.get("bufferAfterMinutes") or 0))
    blocked: list[tuple[datetime, datetime]] = []
    for b_start, b_end in busy_intervals:
        bs = b_start.astimezone(timezone.utc) - buf_before
        be = b_end.astimezone(timezone.utc) + buf_after
        blocked.append((bs, be))
    blocked.sort(key=lambda pair: pair[0])

    dur_td = timedelta(minutes=duration_minutes)
    max_slots = int(scheduling_rules.get("maxSlotsToDisplay") or 6)

    # Align candidate start to 15-minute boundary if pushed forward by min_notice
    cursor = effective_start
    rem_minutes = cursor.minute % 15
    if rem_minutes != 0 or cursor.second != 0 or cursor.microsecond != 0:
        cursor = cursor.replace(second=0, microsecond=0) + timedelta(minutes=(15 - rem_minutes))

    slots: list[tuple[datetime, datetime]] = []
    while cursor + dur_td <= effective_end and len(slots) < max_slots:
        cand_start_utc = cursor.astimezone(timezone.utc)
        cand_end_utc = (cursor + dur_td).astimezone(timezone.utc)

        overlapping_end: datetime | None = None
        for b_start_utc, b_end_utc in blocked:
            if b_start_utc < cand_end_utc and b_end_utc > cand_start_utc:
                overlapping_end = b_end_utc
                break

        if overlapping_end is not None:
            next_local = overlapping_end.astimezone(tz)
            rem = next_local.minute % 15
            if rem != 0 or next_local.second != 0 or next_local.microsecond != 0:
                next_local = next_local.replace(second=0, microsecond=0) + timedelta(minutes=(15 - rem))
            cursor = max(next_local, cursor + timedelta(minutes=15))
            continue

        slots.append((cand_start_utc, cand_end_utc))
        cursor = cursor + dur_td

    if not slots:
        return [], "No open appointment slots are available in the requested window."
    return slots, None
