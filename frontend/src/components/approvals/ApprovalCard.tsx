import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { formatDistanceToNow } from "date-fns"
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  Clock,
  Edit3,
  ExternalLink,
  HelpCircle,
  Mail,
  RefreshCw,
  Send,
  Sparkles,
  Video,
  XCircle,
} from "lucide-react"
import type { ApprovalCategory, ApprovalRequest, TeamMember } from "@/types"
import { GlassCard } from "@/components/common/GlassCard"
import { SourceBadge } from "@/components/common/SourceBadge"
import { ConfidenceIndicator } from "@/components/common/ConfidenceIndicator"
import { StatusBadge } from "@/components/common/StatusBadge"
import { FilterDropdown } from "@/components/common/FilterDropdown"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"

const categoryLabels: Record<ApprovalCategory, string> = {
  low_confidence: "Low Confidence",
  sensitive_request: "Sensitive Request",
  complaint: "Complaint",
  human_requested: "Human Requested",
  action_approval: "Action Approval",
  appointment_booking: "Appointment Booking",
  email_send: "Confirmation Email",
}

interface SlotOption {
  slot_id: string
  start_time: string
  end_time: string
  local_label: string
  selected?: boolean
}

interface ApprovalCardProps {
  request: ApprovalRequest
  teamMembers: TeamMember[]
  onApprove: (
    id: string,
    options: { editedResponse?: string; editedSubject?: string; selectedSlotId?: string }
  ) => void
  onReject: (id: string) => void
  onRequestMoreInfo: (id: string) => void
  onReassign: (id: string, ownerId: string) => void
  onUpdateDraft: (id: string, text: string) => void
  onSearchAlternativeDates?: (appointmentId: string) => void
  onRegenerateDraft?: (approvalId: string) => void
}

export function ApprovalCard({
  request,
  teamMembers,
  onApprove,
  onReject,
  onRequestMoreInfo,
  onReassign,
  onUpdateDraft,
  onSearchAlternativeDates,
  onRegenerateDraft,
}: ApprovalCardProps) {
  const navigate = useNavigate()
  const meta = (request.metadata_json ?? {}) as Record<string, unknown>
  const slots = Array.isArray(meta.slots) ? (meta.slots as SlotOption[]) : []
  const appointmentId = typeof meta.appointment_id === "string" ? meta.appointment_id : null

  const initialSlotId =
    (typeof meta.selected_slot_id === "string" ? meta.selected_slot_id : null) ??
    slots.find((s) => s.selected)?.slot_id ??
    slots[0]?.slot_id ??
    null

  const [editing, setEditing] = useState(false)
  const [draftText, setDraftText] = useState(request.suggested_response)
  const [subjectText, setSubjectText] = useState(
    typeof meta.subject === "string" ? meta.subject : ""
  )
  const [selectedSlotId, setSelectedSlotId] = useState<string | null>(initialSlotId)

  const isPending = request.status === "pending" || request.status === "needs_information"
  const isBooking = request.approval_type === "appointment_booking"
  const isEmailSend = request.approval_type === "email_send"

  return (
    <GlassCard variant="glass" className="p-5 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => navigate(`/leads/${request.lead_id}`)}
              className="inline-flex items-center gap-1.5 text-base font-semibold text-[var(--text-primary)] hover:text-[#7167F8] cursor-pointer"
            >
              <span>{request.customer_name}</span>
              <ExternalLink className="h-3.5 w-3.5 opacity-60" />
            </button>
            {request.company && (
              <span className="text-xs text-[var(--text-secondary)]">· {request.company}</span>
            )}
            <SourceBadge source={request.source} />
            <Badge variant={isBooking || isEmailSend ? "default" : "secondary"}>
              {categoryLabels[request.approval_type] ?? request.approval_type}
            </Badge>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--text-muted)]">
            <span>{formatDistanceToNow(new Date(request.created_at), { addSuffix: true })}</span>
            <span>·</span>
            <span className="flex items-center gap-1.5">
              AI Confidence: <ConfidenceIndicator confidence={request.confidence} />
            </span>
            {request.expires_at && isPending && (
              <>
                <span>·</span>
                <span className="flex items-center gap-1 text-[#C67E16] dark:text-[#FBBF24]">
                  <Clock className="h-3 w-3" />
                  Expires {formatDistanceToNow(new Date(request.expires_at), { addSuffix: true })}
                </span>
              </>
            )}
          </div>
        </div>

        <StatusBadge status={request.status} />
      </div>

      <div className="flex items-start gap-2.5 rounded-[12px] border border-[#E9A23B]/30 bg-[#E9A23B]/10 px-3.5 py-2.5 text-xs">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#C67E16] dark:text-[#FBBF24]" />
        <div>
          <span className="font-semibold text-[var(--text-primary)]">Review Gate: </span>
          <span className="text-[var(--text-secondary)]">{request.reason}</span>
        </div>
      </div>

      {/* Appointment Booking Slot Selection Section */}
      {isBooking && (
        <div className="rounded-[14px] border border-[#7167F8]/25 bg-[#7167F8]/5 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-semibold text-[#7167F8]">
              <Calendar className="h-4 w-4" />
              <span>Available Google Calendar Slots</span>
            </div>
            <span className="text-[11px] text-[var(--text-secondary)]">
              Calendar: {String(meta.calendar_id ?? "primary")} · {String(meta.duration_minutes ?? 30)} min ·{" "}
              {String(meta.timezone ?? "UTC")}
            </span>
          </div>

          {slots.length > 0 ? (
            <div className="grid gap-2 sm:grid-cols-2">
              {slots.map((slot) => {
                const isSelected = selectedSlotId === slot.slot_id
                return (
                  <button
                    key={slot.slot_id}
                    type="button"
                    disabled={!isPending}
                    onClick={() => setSelectedSlotId(slot.slot_id)}
                    className={cn(
                      "flex items-center justify-between rounded-[12px] border px-3 py-2.5 text-left text-xs transition-all",
                      isPending && "cursor-pointer",
                      isSelected
                        ? "border-[#7167F8] bg-[#7167F8]/14 text-[var(--text-primary)] shadow-xs"
                        : "border-[var(--border-subtle)] bg-[var(--surface-primary)] text-[var(--text-secondary)] hover:border-[#7167F8]/40"
                    )}
                  >
                    <span className="font-medium">{slot.local_label}</span>
                    {isSelected && (
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-[#7167F8]" />
                    )}
                  </button>
                )
              })}
            </div>
          ) : (
            <p className="text-xs text-[var(--text-secondary)]">
              No available slots attached; search alternative dates.
            </p>
          )}

          {isPending && appointmentId && onSearchAlternativeDates && (
            <div className="flex justify-end">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => onSearchAlternativeDates(appointmentId)}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Search Alternative Dates
              </Button>
            </div>
          )}
        </div>
      )}

      {/* Email Send Details Section */}
      {isEmailSend && (
        <div className="rounded-[14px] border border-[#16A37A]/25 bg-[#16A37A]/5 p-4 space-y-2.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold text-[#16A37A]">
              <Mail className="h-4 w-4" />
              <span>Confirmation Email Preview (Requires Human Approval)</span>
            </div>
            {Boolean(meta.is_ai_generated) && (
              <Badge variant="default" className="text-[10px]">
                <Sparkles className="h-3 w-3" /> AI-Generated Draft
              </Badge>
            )}
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            <div>
              <span className="text-[var(--text-muted)]">Recipient: </span>
              <span className="font-medium text-[var(--text-primary)]">
                {String(meta.recipient_email ?? "Missing email")}
              </span>
            </div>
            <div>
              <span className="text-[var(--text-muted)]">Appointment: </span>
              <span className="font-medium text-[var(--text-primary)]">
                {String(meta.appointment_date ?? "")} · {String(meta.appointment_time ?? "")} (
                {String(meta.timezone ?? "")})
              </span>
            </div>
          </div>
          {typeof meta.meeting_url === "string" && meta.meeting_url && (
            <div className="flex items-center gap-2">
              <Video className="h-3.5 w-3.5 text-[#16A37A]" />
              <a
                href={meta.meeting_url}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-[#7167F8] hover:underline truncate"
              >
                {meta.meeting_url}
              </a>
            </div>
          )}
          <div className="space-y-1">
            <span className="text-[var(--text-muted)]">Subject:</span>
            {editing ? (
              <Input
                value={subjectText}
                onChange={(e) => setSubjectText(e.target.value)}
                className="h-8 text-xs"
              />
            ) : (
              <p className="font-semibold text-[var(--text-primary)]">{subjectText}</p>
            )}
          </div>
        </div>
      )}

      <div className="grid gap-3 lg:grid-cols-2">
        <div className="rounded-[13px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            {isBooking ? "Customer Request" : isEmailSend ? "Booked Slot" : "Original Customer Message"}
          </p>
          <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-primary)]">
            "{request.original_message}"
          </p>
        </div>

        <div className="rounded-[13px] border border-[#7167F8]/20 bg-[#7167F8]/5 p-3.5 space-y-2">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#7167F8]">
            <Sparkles className="h-3.5 w-3.5" />
            <span>AI Analysis & Recommendation</span>
          </div>
          <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{request.ai_analysis}</p>
          <p className="text-xs font-medium text-[#7167F8]">
            Recommendation: {request.ai_recommendation}
          </p>
        </div>
      </div>

      {!isBooking && (
        <div className="rounded-[13px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3.5">
          <div className="mb-2 flex items-center justify-between gap-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              {isEmailSend ? "Email Body" : "Suggested Response Draft"}
            </p>
            {isPending && (
              <div className="flex items-center gap-1.5">
                {isEmailSend && onRegenerateDraft && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => onRegenerateDraft(request.id)}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Regenerate
                  </Button>
                )}
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    if (editing) {
                      onUpdateDraft(request.id, draftText)
                    }
                    setEditing((v) => !v)
                  }}
                >
                  <Edit3 className="h-3.5 w-3.5" />
                  {editing ? "Save Draft" : "Edit"}
                </Button>
              </div>
            )}
          </div>

          {editing ? (
            <Textarea
              value={draftText}
              onChange={(e) => setDraftText(e.target.value)}
              className="min-h-[120px] text-xs"
            />
          ) : (
            <p className="text-xs leading-relaxed text-[var(--text-primary)] whitespace-pre-wrap">
              {draftText || "No response draft attached."}
            </p>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-subtle)] pt-3">
        <div className="flex items-center gap-2">
          <span className="text-xs text-[var(--text-muted)]">Reviewer:</span>
          {teamMembers.length > 0 && (
            <FilterDropdown
              value={request.assigned_to_id ?? teamMembers[0].id}
              onChange={(ownerId) => onReassign(request.id, ownerId)}
              options={teamMembers.map((m) => ({ label: m.full_name, value: m.id }))}
              className="h-8 w-[170px] text-xs"
            />
          )}
        </div>

        {isPending ? (
          <div className="flex flex-wrap items-center gap-2">
            {!isBooking && !isEmailSend && (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => onRequestMoreInfo(request.id)}
              >
                <HelpCircle className="h-3.5 w-3.5" />
                Needs Info
              </Button>
            )}
            <Button
              type="button"
              variant="destructive"
              size="sm"
              onClick={() => onReject(request.id)}
            >
              <XCircle className="h-3.5 w-3.5" />
              Reject
            </Button>
            <Button
              type="button"
              variant="success"
              size="sm"
              disabled={isBooking && !selectedSlotId}
              onClick={() =>
                onApprove(request.id, {
                  editedResponse: isBooking ? undefined : draftText,
                  editedSubject: isEmailSend ? subjectText : undefined,
                  selectedSlotId: isBooking ? (selectedSlotId ?? undefined) : undefined,
                })
              }
            >
              {isEmailSend ? (
                <>
                  <Send className="h-3.5 w-3.5" />
                  Approve & Send Email
                </>
              ) : isBooking ? (
                <>
                  <Calendar className="h-3.5 w-3.5" />
                  Confirm & Book Slot
                </>
              ) : (
                <>
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve
                </>
              )}
            </Button>
          </div>
        ) : (
          <p className="text-xs text-[var(--text-secondary)]">
            Reviewed by <span className="font-semibold">{request.reviewed_by_name ?? "Reviewer"}</span>
          </p>
        )}
      </div>
    </GlassCard>
  )
}
