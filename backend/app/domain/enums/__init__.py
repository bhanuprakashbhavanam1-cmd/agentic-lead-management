from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    SALES_AGENT = "sales_agent"


class LeadSource(str, Enum):
    INSTAGRAM = "Instagram"
    WEBSITE = "Website"


class LeadCategory(str, Enum):
    HOT = "hot"
    WARM = "warm"
    COLD = "cold"


class LeadStatus(str, Enum):
    NEW = "New"
    AI_QUALIFIED = "AI Qualified"
    PENDING_APPROVAL = "Pending Approval"
    FOLLOWUP_SCHEDULED = "Follow-up Scheduled"
    MEETING_BOOKED = "Meeting Booked"
    CONVERTED = "Converted"
    NURTURE = "Nurture"
    ARCHIVED = "Archived"


class ConversationStatus(str, Enum):
    OPEN = "Open"
    WAITING_ON_CUSTOMER = "Waiting on Customer"
    AI_DRAFT_READY = "AI Draft Ready"
    RESOLVED = "Resolved"


class MessageSenderType(str, Enum):
    CUSTOMER = "customer"
    HUMAN = "human"
    AI_DRAFT = "ai_draft"


class ApprovalType(str, Enum):
    LOW_CONFIDENCE = "low_confidence"
    SENSITIVE_REQUEST = "sensitive_request"
    COMPLAINT = "complaint"
    HUMAN_REQUESTED = "human_requested"
    ACTION_APPROVAL = "action_approval"
    APPOINTMENT_BOOKING = "appointment_booking"
    EMAIL_SEND = "email_send"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_INFORMATION = "needs_information"
    CANCELLED = "cancelled"


class ActivityActor(str, Enum):
    AI = "AI"
    HUMAN = "Human"
    SYSTEM = "System"


class WorkflowExecutionStatus(str, Enum):
    QUEUED = "Queued"
    RUNNING = "Running"
    COMPLETED = "Completed"
    AWAITING_HUMAN_REVIEW = "Awaiting Human Review"
    FAILED = "Failed"


class FollowUpStatus(str, Enum):
    PENDING = "Pending"
    COMPLETED = "Completed"
    OVERDUE = "Overdue"
    CANCELLED = "Cancelled"


class AppointmentStatus(str, Enum):
    REQUESTED = "requested"
    NEEDS_CLARIFICATION = "needs_clarification"
    CHECKING_AVAILABILITY = "checking_availability"
    AWAITING_SLOT_SELECTION = "awaiting_slot_selection"
    AWAITING_BOOKING_APPROVAL = "awaiting_booking_approval"
    BOOKING_IN_PROGRESS = "booking_in_progress"
    BOOKED = "booked"
    MEETING_LINK_PENDING = "meeting_link_pending"
    BOOKING_FAILED = "booking_failed"
    RESCHEDULE_REQUESTED = "reschedule_requested"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class SlotAvailabilityStatus(str, Enum):
    AVAILABLE = "available"
    SELECTED = "selected"
    BOOKED = "booked"
    UNAVAILABLE = "unavailable"
    EXPIRED = "expired"


class NotificationType(str, Enum):
    AVAILABILITY_RECEIVED = "availability_received"
    CLARIFICATION_REQUIRED = "clarification_required"
    AVAILABILITY_CHECKED = "availability_checked"
    APPOINTMENT_AWAITING_APPROVAL = "appointment_awaiting_approval"
    APPOINTMENT_APPROVED = "appointment_approved"
    APPOINTMENT_BOOKED = "appointment_booked"
    APPOINTMENT_BOOKING_FAILED = "appointment_booking_failed"
    MEET_LINK_GENERATED = "meet_link_generated"
    CONFIRMATION_EMAIL_READY = "confirmation_email_ready"
    EMAIL_AWAITING_APPROVAL = "email_awaiting_approval"
    EMAIL_SENT = "email_sent"
    EMAIL_FAILED = "email_failed"
    RESCHEDULE_REQUESTED = "reschedule_requested"
    APPOINTMENT_CANCELLED = "appointment_cancelled"

