import json
import re
from datetime import datetime, timezone
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import ValidationError

from app.agents.checkpointer import DatabaseCheckpointSaver
from app.agents.graph import get_configured_provider
from app.agents.prompts.qualification_prompts import sanitize_draft_signoff
from app.agents.prompts.scheduling_prompts import (
    CLARIFICATION_SYSTEM_PROMPT,
    SCHEDULING_EXTRACTION_SYSTEM_PROMPT,
    build_clarification_user_prompt,
    build_scheduling_extraction_prompt,
)
from app.agents.providers.base import AIProviderError, BaseAIProvider
from app.agents.validators.qualification_validator import extract_json_object
from app.database.session import SessionLocal
from app.schemas.scheduling import AppointmentRequest
from app.services.scheduling_rules import resolve_date_expression


class SchedulingGraphState(TypedDict, total=False):
    workspace_id: str
    lead_id: str
    conversation_id: str
    appointment_id: str | None
    customer_name: str
    company: str | None
    customer_email: str | None
    lead_requirement: str
    recent_messages: list[str]
    latest_message: str
    sender_name: str | None
    sender_company: str | None
    configured_timezone: str | None
    configured_duration_minutes: int | None
    auto_send_clarification: bool
    has_active_appointment: bool
    scheduling_rules: dict[str, Any]

    # Extraction & intent
    cleaned_message: str
    intent: str
    extracted: dict[str, Any]
    missing_fields: list[str]
    clarification_reasons: list[str]
    requires_clarification: bool
    clarification_draft: str | None

    # Calendar availability & approvals
    available_slots: list[dict[str, Any]]
    booking_approval_id: str | None
    selected_slot_id: str | None
    booking_approved: bool
    calendar_event_id: str | None
    meeting_url: str | None

    # Confirmation email & final outcome
    confirmation_email_draft: str | None
    email_approval_id: str | None
    email_approved: bool
    email_sent: bool
    outcome_status: str
    error_message: str | None


def _heuristic_extract_scheduling(state: SchedulingGraphState) -> AppointmentRequest:
    text = (state.get("cleaned_message") or state.get("latest_message") or "").strip()
    lower = text.lower()

    # Extract explicit ISO date YYYY-MM-DD if present
    iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    preferred_date = iso_match.group(1) if iso_match else None

    date_expr = None
    if not preferred_date:
        for kw in (
            "next weekend",
            "this weekend",
            "tomorrow",
            "today",
            "next monday",
            "next tuesday",
            "next wednesday",
            "next thursday",
            "next friday",
            "next saturday",
            "next sunday",
            "this monday",
            "this tuesday",
            "this wednesday",
            "this thursday",
            "this friday",
            "this saturday",
            "this sunday",
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        ):
            if re.search(rf"\b{re.escape(kw)}\b", lower):
                date_expr = kw.capitalize() if len(kw.split()) == 1 else kw
                break

    # Parse times like "9:00 AM and 5:00 PM" or "9 AM - 5 PM"
    time_matches = re.findall(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", lower)
    start_time = None
    end_time = None
    if len(time_matches) >= 1:
        h, m, ap = int(time_matches[0][0]), int(time_matches[0][1] or "0"), time_matches[0][2]
        if ap == "pm" and h != 12:
            h += 12
        elif ap == "am" and h == 12:
            h = 0
        start_time = f"{h:02d}:{m:02d}"
    if len(time_matches) >= 2:
        h, m, ap = int(time_matches[1][0]), int(time_matches[1][1] or "0"), time_matches[1][2]
        if ap == "pm" and h != 12:
            h += 12
        elif ap == "am" and h == 12:
            h = 0
        end_time = f"{h:02d}:{m:02d}"

    dur_match = re.search(r"\b(\d{2,3})\s*(?:min|mins|minutes)\b", lower)
    duration = int(dur_match.group(1)) if dur_match else None

    tz_match = re.search(r"\b(Asia/[A-Za-z_]+|America/[A-Za-z_]+|Europe/[A-Za-z_]+|UTC)\b", text)
    tz = tz_match.group(1) if tz_match else None

    if any(w in lower for w in ("cancel", "call off", "won't make it", "cannot make it")):
        intent = "cancel_meeting"
    elif any(w in lower for w in ("reschedule", "move the meeting", "change the time", "push to")):
        intent = "reschedule_meeting"
    elif state.get("has_active_appointment") and (preferred_date or date_expr or start_time or tz or duration):
        intent = "availability_response"
    elif any(
        w in lower
        for w in (
            "schedule",
            "book",
            "meeting",
            "call",
            "slot",
            "available",
            "availability",
            "works for me",
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
            "tomorrow",
        )
    ) or (preferred_date and start_time):
        intent = "schedule_meeting"
    elif "?" in text and not any(t in lower for t in ("am", "pm", "meeting", "schedule", "call")):
        intent = "general_question"
    else:
        intent = "unrelated"

    email_match = re.search(r"\b[^@\s]+@[^@\s]+\.[^@\s]+\b", text)
    cust_email = email_match.group(0) if email_match else state.get("customer_email")

    missing: list[str] = []
    if not preferred_date:
        missing.append("preferred_date")
    if not start_time:
        missing.append("preferred_start_time")
    if not (tz or state.get("configured_timezone")):
        missing.append("timezone")
    if not (duration or state.get("configured_duration_minutes")):
        missing.append("meeting_duration_minutes")
    if not cust_email:
        missing.append("customer_email")

    return AppointmentRequest(
        lead_id=state.get("lead_id"),
        conversation_id=state.get("conversation_id"),
        intent=intent,  # type: ignore[arg-type]
        preferred_date=preferred_date,
        date_expression=date_expr,
        preferred_start_time=start_time,
        preferred_end_time=end_time,
        timezone=tz,
        meeting_duration_minutes=duration,
        meeting_purpose=state.get("lead_requirement", "Project Consultation")[:160],
        customer_email=cust_email,
        missing_fields=missing,
        confidence=0.78 if intent != "unrelated" else 0.65,
        requires_clarification=bool(missing) and intent in {"schedule_meeting", "availability_response"},
        explanation="Deterministic fallback scheduling extraction.",
    )


def receive_customer_message_node(state: SchedulingGraphState) -> dict:
    raw = state.get("latest_message", "")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return {"cleaned_message": cleaned}


def make_extract_scheduling_node(provider: BaseAIProvider):
    def extract_appointment_details_node(state: SchedulingGraphState) -> dict:
        if not provider.is_configured:
            req = _heuristic_extract_scheduling(state)
            return {
                "intent": req.intent,
                "extracted": req.model_dump(),
            }

        prompt = build_scheduling_extraction_prompt(
            customer_name=state.get("customer_name", "Customer"),
            company=state.get("company"),
            customer_email=state.get("customer_email"),
            lead_requirement=state.get("lead_requirement", ""),
            current_utc_iso=datetime.now(timezone.utc).isoformat(),
            configured_timezone=state.get("configured_timezone"),
            configured_duration_minutes=state.get("configured_duration_minutes"),
            recent_messages=state.get("recent_messages", []),
            latest_message=state.get("cleaned_message", state.get("latest_message", "")),
        )
        try:
            raw = provider.generate_structured_json(SCHEDULING_EXTRACTION_SYSTEM_PROMPT, prompt)
            data = json.loads(extract_json_object(raw))
            data["lead_id"] = state.get("lead_id")
            data["conversation_id"] = state.get("conversation_id")
            parsed = AppointmentRequest.model_validate(data)
            return {
                "intent": parsed.intent,
                "extracted": parsed.model_dump(),
            }
        except (AIProviderError, json.JSONDecodeError, ValidationError, TypeError):
            req = _heuristic_extract_scheduling(state)
            return {
                "intent": req.intent,
                "extracted": req.model_dump(),
            }

    return extract_appointment_details_node


def detect_scheduling_intent_node(state: SchedulingGraphState) -> dict:
    extracted = state.get("extracted") or {}
    intent = str(extracted.get("intent") or state.get("intent") or "unrelated")
    return {"intent": intent}


def validate_extracted_details_node(state: SchedulingGraphState) -> dict:
    intent = state.get("intent", "unrelated")
    if intent in {"general_question", "unrelated", "cancel_meeting"}:
        return {
            "missing_fields": [],
            "clarification_reasons": [],
            "requires_clarification": False,
        }

    extracted = dict(state.get("extracted") or {})
    missing: list[str] = []
    reasons: list[str] = []

    eff_tz = extracted.get("timezone") or state.get("configured_timezone")
    if not eff_tz:
        missing.append("timezone")
        reasons.append("Could you confirm your preferred time zone?")

    eff_dur = extracted.get("meeting_duration_minutes") or state.get("configured_duration_minutes")
    if not eff_dur:
        missing.append("meeting_duration_minutes")
        reasons.append("Would a 30-minute or 60-minute introductory discussion work for you?")

    if eff_tz:
        date_res = resolve_date_expression(
            preferred_date=extracted.get("preferred_date"),
            date_expression=extracted.get("date_expression"),
            tz_name=eff_tz,
        )
        if not date_res.valid or date_res.resolved_date is None:
            missing.append("preferred_date")
            if date_res.clarification_reason:
                reasons.append(date_res.clarification_reason)
        else:
            extracted["preferred_date"] = date_res.resolved_date.isoformat()
    elif not extracted.get("preferred_date"):
        missing.append("preferred_date")
        date_expr = extracted.get("date_expression")
        reasons.append(
            f"Could you confirm which {date_expr} (exact date) you would prefer?"
            if date_expr
            else "Could you share your preferred meeting date?"
        )

    if not extracted.get("preferred_start_time"):
        missing.append("preferred_start_time")
        reasons.append("What time window works best for you (including AM/PM)?")

    cust_email = extracted.get("customer_email") or state.get("customer_email")
    if not cust_email:
        missing.append("customer_email")
        reasons.append("Could you share the best email address for the calendar invitation?")

    confidence = float(extracted.get("confidence", 0.7))
    if confidence < 0.55 and not reasons:
        reasons.append("Low extraction confidence; please confirm your preferred date and time.")

    dedup_missing = list(dict.fromkeys(missing))
    requires_clarification = len(dedup_missing) > 0 or confidence < 0.55

    return {
        "extracted": extracted,
        "missing_fields": dedup_missing,
        "clarification_reasons": reasons,
        "requires_clarification": requires_clarification,
    }


def make_clarification_node(provider: BaseAIProvider):
    def generate_clarification_node(state: SchedulingGraphState) -> dict:
        reasons = state.get("clarification_reasons") or []
        missing = state.get("missing_fields") or []
        first_name = (state.get("customer_name") or "there").split(" ")[0]
        sender_name = state.get("sender_name")
        sender_company = state.get("sender_company")

        signoff = (
            f"\n\nBest regards,\n{sender_name}\n{sender_company}"
            if sender_name and sender_company
            else (f"\n\nBest regards,\n{sender_name or sender_company or 'Our Team'}")
        )
        questions = " ".join(reasons) if reasons else "Could you confirm your preferred date, time, and timezone?"
        draft = f"Hi {first_name},\n\nThank you for getting back to us! {questions}{signoff}"

        if provider.is_configured:
            try:
                prompt = build_clarification_user_prompt(
                    customer_name=state.get("customer_name", "Customer"),
                    missing_fields=missing,
                    clarification_reasons=reasons,
                    latest_message=state.get("cleaned_message", ""),
                    sender_name=sender_name,
                    sender_company=sender_company,
                )
                generated = provider.generate_text(CLARIFICATION_SYSTEM_PROMPT, prompt)
                if generated:
                    draft = sanitize_draft_signoff(
                        generated,
                        sender_name=sender_name,
                        sender_company=sender_company,
                    )
            except AIProviderError:
                pass

        return {
            "clarification_draft": draft,
            "outcome_status": "needs_clarification",
        }

    return generate_clarification_node


def wait_booking_approval_node(state: SchedulingGraphState) -> dict:
    decision = interrupt(
        {
            "gate": "appointment_booking",
            "appointment_id": state.get("appointment_id"),
            "booking_approval_id": state.get("booking_approval_id"),
            "available_slots": state.get("available_slots", []),
        }
    )
    if isinstance(decision, dict):
        return {
            "booking_approved": bool(decision.get("approved", False)),
            "selected_slot_id": decision.get("selected_slot_id"),
            "calendar_event_id": decision.get("calendar_event_id"),
            "meeting_url": decision.get("meeting_url"),
            "email_approval_id": decision.get("email_approval_id"),
            "outcome_status": "booked" if decision.get("approved") else "rejected",
        }
    return {"booking_approved": False, "outcome_status": "rejected"}


def wait_email_approval_node(state: SchedulingGraphState) -> dict:
    decision = interrupt(
        {
            "gate": "email_send",
            "appointment_id": state.get("appointment_id"),
            "email_approval_id": state.get("email_approval_id"),
        }
    )
    if isinstance(decision, dict):
        return {
            "email_approved": bool(decision.get("approved", False)),
            "email_sent": bool(decision.get("sent", False)),
            "outcome_status": "completed" if decision.get("sent") else "email_rejected",
        }
    return {"email_approved": False, "email_sent": False, "outcome_status": "email_rejected"}


def _route_after_validation(state: SchedulingGraphState) -> str:
    intent = state.get("intent", "unrelated")
    if intent in {"general_question", "unrelated"}:
        return "unrelated"
    if intent == "cancel_meeting":
        return "cancel"
    if state.get("requires_clarification"):
        return "clarify"
    return "proceed"


def build_scheduling_graph(
    provider: BaseAIProvider | None = None,
    *,
    checkpointer: DatabaseCheckpointSaver | None = None,
):
    active_provider = provider or get_configured_provider()
    saver = checkpointer or DatabaseCheckpointSaver(SessionLocal)

    builder = StateGraph(SchedulingGraphState)
    builder.add_node("receive_customer_message", receive_customer_message_node)
    builder.add_node("extract_appointment_details", make_extract_scheduling_node(active_provider))
    builder.add_node("detect_scheduling_intent", detect_scheduling_intent_node)
    builder.add_node("validate_extracted_details", validate_extracted_details_node)
    builder.add_node("generate_clarification", make_clarification_node(active_provider))
    builder.add_node("wait_booking_approval", wait_booking_approval_node)
    builder.add_node("wait_email_approval", wait_email_approval_node)

    builder.add_edge(START, "receive_customer_message")
    builder.add_edge("receive_customer_message", "extract_appointment_details")
    builder.add_edge("extract_appointment_details", "detect_scheduling_intent")
    builder.add_edge("detect_scheduling_intent", "validate_extracted_details")
    builder.add_conditional_edges(
        "validate_extracted_details",
        _route_after_validation,
        {
            "unrelated": END,
            "cancel": END,
            "clarify": "generate_clarification",
            "proceed": "wait_booking_approval",
        },
    )
    builder.add_edge("generate_clarification", END)
    builder.add_edge("wait_booking_approval", "wait_email_approval")
    builder.add_edge("wait_email_approval", END)

    return builder.compile(checkpointer=saver)
