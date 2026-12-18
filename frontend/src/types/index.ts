export type UserRole = "admin" | "manager" | "sales_agent"
export type LeadSource = "Instagram" | "Website"
export type LeadCategory = "hot" | "warm" | "cold"
export type LeadStatus =
  | "New"
  | "AI Qualified"
  | "Pending Approval"
  | "Follow-up Scheduled"
  | "Meeting Booked"
  | "Converted"
  | "Nurture"
  | "Archived"

export type ApprovalCategory =
  | "low_confidence"
  | "sensitive_request"
  | "complaint"
  | "human_requested"
  | "action_approval"
  | "appointment_booking"
  | "email_send"

export type ApprovalStatus =
  | "pending"
  | "approved"
  | "rejected"
  | "needs_information"
  | "cancelled"

export type ActivityActor = "AI" | "Human" | "System"

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface AuthUser {
  id: string
  workspace_id: string
  full_name: string
  email: string
  role: UserRole
  is_active: boolean
  avatar_color: string
  created_at: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: AuthUser
}

export interface LeadNote {
  id: string
  lead_id: string
  author_id: string | null
  author_name: string
  content: string
  created_at: string
  updated_at: string
}

export interface Lead {
  id: string
  workspace_id: string
  lead_code: string
  name: string
  email: string | null
  phone: string | null
  company: string | null
  industry: string | null
  company_size: string | null
  location: string | null
  preferred_channel: string
  source: LeadSource
  source_external_id: string | null
  requirement: string
  budget: string | null
  timeline: string | null
  decision_maker: boolean | null
  decision_maker_status: string
  category: LeadCategory
  score: number
  confidence: number
  qualification_reason: string | null
  qualification_signals: {
    signals?: string[]
    missing_information?: string[]
    is_complaint?: boolean
    requests_human?: boolean
    contains_sensitive_or_legal?: boolean
    validation_errors?: string[]
  }
  recommended_action: string | null
  scoring_rule_version: string
  ai_model_name: string | null
  ai_prompt_version: string | null
  status: LeadStatus
  owner_id: string | null
  owner_name: string | null
  human_review_required: boolean
  opted_out: boolean
  created_at: string
  updated_at: string
  notes: LeadNote[]
}

export interface LeadCreatePayload {
  name: string
  email?: string | null
  phone?: string | null
  company?: string | null
  industry?: string | null
  company_size?: string | null
  location?: string | null
  source: LeadSource
  requirement: string
  budget?: string | null
  timeline?: string | null
  preferred_channel?: string
  run_qualification_async?: boolean
}

export interface LeadUpdatePayload {
  name?: string
  email?: string | null
  phone?: string | null
  company?: string | null
  location?: string | null
  requirement?: string
  budget?: string | null
  timeline?: string | null
  opted_out?: boolean
}

export interface LeadCreateResponse {
  lead: Lead
  workflow_execution_id: string | null
  qualification_status: string
  potential_duplicates: Array<{
    lead_id: string
    lead_code: string
    name: string
    email: string | null
    phone: string | null
    match_reason: string
  }>
}

export interface ConversationMessage {
  id: string
  conversation_id: string
  sender_type: "customer" | "human" | "ai_draft"
  sender_name: string
  subject?: string | null
  content: string
  message_type: string
  delivery_status: string
  is_ai_generated: boolean
  metadata_json?: Record<string, unknown>
  created_at: string
}

export interface Conversation {
  id: string
  workspace_id: string
  lead_id: string
  customer_name: string
  company: string | null
  source: LeadSource
  external_conversation_id: string | null
  status: "Open" | "Waiting on Customer" | "AI Draft Ready" | "Resolved"
  assigned_user_id: string | null
  assigned_user_name: string | null
  unread_count: number
  opted_out: boolean
  last_message_preview: string
  last_message_at: string
  created_at: string
  updated_at: string
  messages: ConversationMessage[]
}

export interface ApprovalRequest {
  id: string
  workspace_id: string
  lead_id: string
  conversation_id: string | null
  customer_name: string
  company: string | null
  source: LeadSource
  approval_type: ApprovalCategory
  reason: string
  original_message: string
  ai_analysis: string
  ai_recommendation: string
  suggested_response: string
  confidence: number
  status: ApprovalStatus
  assigned_to_id: string | null
  assigned_to_name: string | null
  reviewed_by: string | null
  reviewed_by_name: string | null
  decision_reason: string | null
  reviewed_at: string | null
  expires_at?: string | null
  metadata_json?: Record<string, unknown>
  created_at: string
}

export interface ActivityEvent {
  id: string
  workspace_id: string
  lead_id: string | null
  lead_code: string | null
  customer_name: string | null
  customer_email: string | null
  user_id: string | null
  actor: ActivityActor
  event_type: string
  event_label: string
  result: string
  description: string
  model_name: string | null
  prompt_version: string | null
  metadata_json: Record<string, unknown>
  created_at: string
}

export interface AuditLogRecord {
  id: string
  workspace_id: string
  actor_id: string | null
  actor_label: string
  action: string
  entity_type: string
  entity_id: string
  previous_value: Record<string, unknown> | null
  new_value: Record<string, unknown> | null
  metadata_json: Record<string, unknown>
  correlation_id: string | null
  created_at: string
}

export interface WorkflowSummary {
  workflow_name: string
  status: string
  total_executions: number
  successful_executions: number
  failed_executions: number
  awaiting_review: number
  avg_processing_ms: number
  last_execution_at: string | null
}

export interface WorkflowExecution {
  id: string
  workspace_id: string
  lead_id: string
  customer_name: string | null
  source: LeadSource | null
  workflow_name: string
  execution_status: string
  routed_branch: string | null
  duration_ms: number
  summary: string | null
  started_at: string
  completed_at: string | null
  error_message: string | null
}

export interface WorkflowNodeTelemetry {
  id: string
  title: string
  subtitle: string
  stage: "ingest" | "process" | "ai" | "route" | "outcome"
  status: "healthy" | "active" | "attention"
  description: string
  last_execution: string | null
  avg_duration_ms: number
  total_count: number
}

export interface AnalyticsOverview {
  total_leads: number
  hot_leads: number
  warm_leads: number
  cold_leads: number
  pending_approvals: number
  converted_leads: number
  conversion_rate: number
  lead_to_meeting_rate: number
  meeting_to_customer_rate: number
  mean_confidence: number
}

export interface TeamMember {
  id: string
  full_name: string
  email: string
  role: UserRole
  avatar_color: string
  is_active: boolean
  assigned_leads_count: number
  pending_approvals_count: number
  conversion_rate: number
  avg_response_time_mins: number
}

export interface IntegrationStatus {
  configured: boolean
  status: string
  label?: string
  provider?: string
}

export interface SchedulingSettings {
  workspaceTimezone: string | null
  selectedCalendarId: string | null
  selectedCalendarName: string | null
  defaultDurationMinutes: number | null
  minDurationMinutes: number
  maxDurationMinutes: number
  bufferBeforeMinutes: number
  bufferAfterMinutes: number
  minAdvanceNoticeMinutes: number
  maxAdvanceBookingDays: number
  workingDays: string[]
  workingHoursStart: string
  workingHoursEnd: string
  allowWeekendBooking: boolean
  maxSlotsToDisplay: number
  autoSendClarification: boolean
  approvalExpiryHours: number
  internalTeamAttendees: string[]
}

export interface AppointmentSlot {
  id: string
  appointment_id: string
  start_time: string
  end_time: string
  timezone: string
  availability_status: string
  selected: boolean
  expires_at: string | null
  created_at: string
}

export type AppointmentStatus =
  | "requested"
  | "needs_clarification"
  | "checking_availability"
  | "awaiting_slot_selection"
  | "awaiting_booking_approval"
  | "booking_in_progress"
  | "booked"
  | "meeting_link_pending"
  | "booking_failed"
  | "reschedule_requested"
  | "cancelled"
  | "completed"

export interface Appointment {
  id: string
  workspace_id: string
  lead_id: string
  lead_name: string | null
  company: string | null
  conversation_id: string | null
  calendar_integration_id: string | null
  calendar_id: string | null
  calendar_event_id: string | null
  meeting_url: string | null
  title: string
  description: string | null
  customer_email: string | null
  start_time: string | null
  end_time: string | null
  timezone: string
  duration_minutes: number
  requested_date: string | null
  date_expression: string | null
  requested_start_time: string | null
  requested_end_time: string | null
  extraction_confidence: number
  ai_explanation: string | null
  extracted_payload: Record<string, unknown>
  status: AppointmentStatus | string
  booking_approval_id: string | null
  email_approval_id: string | null
  confirmation_message_id: string | null
  rescheduled_from_id: string | null
  cancellation_reason: string | null
  last_error: string | null
  created_at: string
  updated_at: string
  slots: AppointmentSlot[]
}

export interface GoogleCalendarStatus {
  oauth_configured: boolean
  connected: boolean
  connection_status: string
  connected_email: string | null
  selected_calendar_id: string | null
  selected_calendar_name: string | null
  token_expires_at: string | null
  requires_reauth: boolean
  last_error: string | null
}

export interface GoogleCalendarInfo {
  id: string
  summary: string
  time_zone: string
  primary: boolean
  access_role: string
}

export interface AppNotification {
  id: string
  workspace_id: string
  recipient_user_id: string | null
  notification_type: string
  title: string
  description: string
  related_lead_id: string | null
  related_conversation_id: string | null
  related_appointment_id: string | null
  related_approval_id: string | null
  is_read: boolean
  read_at: string | null
  created_at: string
}

export interface NotificationListResponse {
  items: AppNotification[]
  unread_count: number
}

export interface AppSettings {
  general: {
    companyName: string
    tagline: string
    businessEmail: string
    timezone: string
    dateFormat: "MMM dd, yyyy" | "dd/MM/yyyy" | "yyyy-MM-dd"
  }
  ai: {
    qualificationEnabled: boolean
    confidenceThreshold: number
    modelDisplay: string
    autoDraftResponses: boolean
    requireReviewBelowThreshold: boolean
    requireReviewForComplaints: boolean
    requireReviewForCustomPricing: boolean
  }
  scoring: {
    budgetWeight: number
    urgencyWeight: number
    buyingIntentWeight: number
    decisionMakerWeight: number
    businessFitWeight: number
  }
  followUpPolicies: {
    hotLeadPolicy: string
    warmLeadPolicy: string
    coldLeadPolicy: string
    maxTouchesPerWeek: number
  }
  templates: {
    welcome: string
    hotResponse: string
    warmResponse: string
    coldNurture: string
    meetingInvite: string
  }
  privacy: {
    maskPiiInDiagnostics: boolean
    dataRetentionDays: number
    optOutRespectEnabled: boolean
    sensitiveKeywords: string
  }
  scheduling?: SchedulingSettings
  integrations?: {
    instagram: IntegrationStatus
    website: IntegrationStatus
    google_calendar: IntegrationStatus
    email?: IntegrationStatus
    microsoft_teams: IntegrationStatus
    ai_provider: IntegrationStatus
  }
}
