import { useMemo, useState } from "react"
import { useNavigate } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { format } from "date-fns"
import {
  Calendar,
  Clock,
  ExternalLink,
  RefreshCw,
  ShieldCheck,
  Video,
  XCircle,
} from "lucide-react"
import { toast } from "sonner"
import { PageContainer } from "@/components/layout/PageContainer"
import { PageHeader } from "@/components/layout/PageHeader"
import { GlassCard } from "@/components/common/GlassCard"
import { EmptyState } from "@/components/feedback/EmptyState"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { ConfirmationDialog } from "@/components/feedback/ConfirmationDialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { appointmentsApi } from "@/services/api/scheduling.api"
import type { Appointment } from "@/types"

type AppointmentTab = "upcoming" | "pending" | "completed" | "cancelled"

export function AppointmentsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<AppointmentTab>("upcoming")
  const [cancelTarget, setCancelTarget] = useState<Appointment | null>(null)
  const [rescheduleTarget, setRescheduleTarget] = useState<Appointment | null>(null)
  const [rescheduleDate, setRescheduleDate] = useState("")
  const [rescheduleStart, setRescheduleStart] = useState("09:00")
  const [rescheduleEnd, setRescheduleEnd] = useState("17:00")

  const apptsQuery = useQuery({
    queryKey: ["appointments"],
    queryFn: () => appointmentsApi.list(),
  })

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["appointments"] })
    queryClient.invalidateQueries({ queryKey: ["approvals"] })
    queryClient.invalidateQueries({ queryKey: ["notifications"] })
    queryClient.invalidateQueries({ queryKey: ["conversations"] })
    queryClient.invalidateQueries({ queryKey: ["activity"] })
  }

  const cancelMutation = useMutation({
    mutationFn: (appt: Appointment) =>
      appointmentsApi.cancel(appt.id, "Cancelled by workspace team"),
    onSuccess: () => {
      invalidateAll()
      toast.success("Appointment cancelled")
      setCancelTarget(null)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Cancellation failed"),
  })

  const rescheduleMutation = useMutation({
    mutationFn: () =>
      appointmentsApi.reschedule(rescheduleTarget!.id, {
        preferred_date: rescheduleDate || undefined,
        preferred_start_time: rescheduleStart || undefined,
        preferred_end_time: rescheduleEnd || undefined,
        reason: "Rescheduled via Appointments view",
      }),
    onSuccess: () => {
      invalidateAll()
      toast.success("Reschedule availability checked and sent for approval")
      setRescheduleTarget(null)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Reschedule failed"),
  })

  const reconcileMutation = useMutation({
    mutationFn: (id: string) => appointmentsApi.reconcileMeet(id),
    onSuccess: () => {
      invalidateAll()
      toast.success("Synchronized appointment with Google Calendar")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Sync failed"),
  })

  const appointments = apptsQuery.data ?? []

  const filtered = useMemo(() => {
    return appointments.filter((a) => {
      if (tab === "upcoming") {
        return a.status === "booked" || a.status === "meeting_link_pending"
      }
      if (tab === "pending") {
        return [
          "requested",
          "needs_clarification",
          "checking_availability",
          "awaiting_slot_selection",
          "awaiting_booking_approval",
          "booking_in_progress",
          "reschedule_requested",
          "booking_failed",
        ].includes(a.status)
      }
      if (tab === "completed") return a.status === "completed"
      return a.status === "cancelled"
    })
  }, [appointments, tab])

  return (
    <PageContainer>
      <PageHeader
        title="Appointments"
        subtitle="Track Google Calendar consultations, Google Meet links, pending booking approvals, and reschedules."
        badge={
          <Badge variant="default">
            <Calendar className="h-3.5 w-3.5" />
            Google Calendar + Meet
          </Badge>
        }
      />

      <Tabs value={tab} onValueChange={(v) => setTab(v as AppointmentTab)}>
        <TabsList>
          <TabsTrigger value="upcoming">Upcoming</TabsTrigger>
          <TabsTrigger value="pending">Pending Approval</TabsTrigger>
          <TabsTrigger value="completed">Completed</TabsTrigger>
          <TabsTrigger value="cancelled">Cancelled</TabsTrigger>
        </TabsList>
      </Tabs>

      {apptsQuery.isLoading ? (
        <LoadingState rows={4} />
      ) : apptsQuery.isError ? (
        <ErrorState
          title="Could not load appointments"
          description={apptsQuery.error.message}
          onRetry={() => apptsQuery.refetch()}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No appointments in this view"
          description="Inbound scheduling replies from leads will automatically appear here."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((appt) => (
            <GlassCard key={appt.id} variant="glass" className="p-5 space-y-3.5">
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="text-sm font-semibold text-[var(--text-primary)] truncate">
                      {appt.title}
                    </h3>
                    <Badge
                      variant={
                        appt.status === "booked"
                          ? "success"
                          : appt.status === "cancelled" || appt.status === "booking_failed"
                            ? "secondary"
                            : "warning"
                      }
                    >
                      {appt.status.replace(/_/g, " ")}
                    </Badge>
                  </div>
                  <p className="text-xs text-[var(--text-secondary)]">
                    {appt.lead_name ?? "Lead"} {appt.company ? `· ${appt.company}` : ""} ·{" "}
                    {appt.customer_email ?? "No email"}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => navigate(`/leads/${appt.lead_id}`)}
                >
                  Lead <ExternalLink className="h-3 w-3" />
                </Button>
              </div>

              <div className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3 text-xs space-y-1.5">
                <div className="flex items-center gap-2 text-[var(--text-primary)]">
                  <Clock className="h-3.5 w-3.5 text-[#7167F8]" />
                  {appt.start_time && appt.end_time ? (
                    <span className="font-medium">
                      {format(new Date(appt.start_time), "EEE, dd MMM yyyy · HH:mm")} –{" "}
                      {format(new Date(appt.end_time), "HH:mm")} ({appt.timezone})
                    </span>
                  ) : (
                    <span>
                      Requested: {appt.requested_date ?? appt.date_expression ?? "Pending date"}{" "}
                      {appt.requested_start_time
                        ? `(${appt.requested_start_time}–${appt.requested_end_time ?? ""})`
                        : ""}{" "}
                      · {appt.timezone}
                    </span>
                  )}
                </div>

                {appt.meeting_url && (
                  <div className="flex items-center gap-2">
                    <Video className="h-3.5 w-3.5 text-[#16A37A]" />
                    <a
                      href={appt.meeting_url}
                      target="_blank"
                      rel="noreferrer"
                      className="font-medium text-[#7167F8] hover:underline truncate"
                    >
                      {appt.meeting_url}
                    </a>
                  </div>
                )}

                {appt.calendar_event_id && (
                  <p className="text-[11px] text-[var(--text-muted)]">
                    Google Event ID: {appt.calendar_event_id}
                  </p>
                )}

                {appt.last_error && (
                  <p className="text-[11px] text-[#E45B65]">{appt.last_error}</p>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <div className="flex flex-wrap items-center gap-2">
                  {appt.conversation_id && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => navigate(`/conversations?id=${appt.conversation_id}`)}
                    >
                      Open Inbox
                    </Button>
                  )}
                  {(appt.booking_approval_id || appt.email_approval_id) &&
                    appt.status !== "cancelled" && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => navigate("/approvals")}
                      >
                        <ShieldCheck className="h-3.5 w-3.5" />
                        Approvals
                      </Button>
                    )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {appt.calendar_event_id && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => reconcileMutation.mutate(appt.id)}
                      disabled={reconcileMutation.isPending}
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      Sync
                    </Button>
                  )}
                  {appt.status === "booked" && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setRescheduleTarget(appt)
                        setRescheduleDate(appt.requested_date ?? "")
                      }}
                    >
                      Reschedule
                    </Button>
                  )}
                  {appt.status !== "cancelled" && appt.status !== "completed" && (
                    <Button
                      variant="destructive"
                      size="sm"
                      onClick={() => setCancelTarget(appt)}
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Cancel
                    </Button>
                  )}
                </div>
              </div>
            </GlassCard>
          ))}
        </div>
      )}

      <ConfirmationDialog
        open={Boolean(cancelTarget)}
        onOpenChange={(open) => !open && setCancelTarget(null)}
        title="Cancel Appointment?"
        description="This cancels the Google Calendar event (if booked) and invalidates pending confirmation drafts."
        confirmLabel="Cancel Appointment"
        onConfirm={() => {
          if (cancelTarget) cancelMutation.mutate(cancelTarget)
        }}
      />

      <Dialog open={Boolean(rescheduleTarget)} onOpenChange={(o) => !o && setRescheduleTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Reschedule Appointment</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">
                New Date (YYYY-MM-DD)
              </label>
              <Input
                type="date"
                value={rescheduleDate}
                onChange={(e) => setRescheduleDate(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Window Start (HH:MM)
                </label>
                <Input
                  value={rescheduleStart}
                  onChange={(e) => setRescheduleStart(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Window End (HH:MM)
                </label>
                <Input
                  value={rescheduleEnd}
                  onChange={(e) => setRescheduleEnd(e.target.value)}
                />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="secondary" onClick={() => setRescheduleTarget(null)}>
              Cancel
            </Button>
            <Button
              onClick={() => rescheduleMutation.mutate()}
              disabled={!rescheduleDate || rescheduleMutation.isPending}
            >
              Search New Slots
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </PageContainer>
  )
}
