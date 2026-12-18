from app.core.exceptions import AppException
from app.domain.enums import LeadStatus

ALLOWED_STATUS_TRANSITIONS: dict[LeadStatus, set[LeadStatus]] = {
    LeadStatus.NEW: {
        LeadStatus.AI_QUALIFIED,
        LeadStatus.PENDING_APPROVAL,
        LeadStatus.NURTURE,
        LeadStatus.ARCHIVED,
    },
    LeadStatus.AI_QUALIFIED: {
        LeadStatus.PENDING_APPROVAL,
        LeadStatus.FOLLOWUP_SCHEDULED,
        LeadStatus.MEETING_BOOKED,
        LeadStatus.NURTURE,
        LeadStatus.CONVERTED,
        LeadStatus.ARCHIVED,
    },
    LeadStatus.PENDING_APPROVAL: {
        LeadStatus.AI_QUALIFIED,
        LeadStatus.FOLLOWUP_SCHEDULED,
        LeadStatus.MEETING_BOOKED,
        LeadStatus.NURTURE,
        LeadStatus.ARCHIVED,
    },
    LeadStatus.FOLLOWUP_SCHEDULED: {
        LeadStatus.MEETING_BOOKED,
        LeadStatus.PENDING_APPROVAL,
        LeadStatus.CONVERTED,
        LeadStatus.NURTURE,
        LeadStatus.ARCHIVED,
    },
    LeadStatus.MEETING_BOOKED: {
        LeadStatus.CONVERTED,
        LeadStatus.FOLLOWUP_SCHEDULED,
        LeadStatus.NURTURE,
        LeadStatus.ARCHIVED,
    },
    LeadStatus.CONVERTED: {
        LeadStatus.ARCHIVED,
    },
    LeadStatus.NURTURE: {
        LeadStatus.AI_QUALIFIED,
        LeadStatus.FOLLOWUP_SCHEDULED,
        LeadStatus.MEETING_BOOKED,
        LeadStatus.CONVERTED,
        LeadStatus.ARCHIVED,
    },
    LeadStatus.ARCHIVED: {
        LeadStatus.NEW,
        LeadStatus.NURTURE,
    },
}


def validate_status_transition(current: LeadStatus, target: LeadStatus) -> None:
    if current == target:
        return
    allowed = ALLOWED_STATUS_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise AppException(
            message=f"Invalid lead status transition from '{current.value}' to '{target.value}'",
            status_code=422,
            code="invalid_status_transition",
            details={
                "current_status": current.value,
                "target_status": target.value,
                "allowed_targets": sorted(s.value for s in allowed),
            },
        )
