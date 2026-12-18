import { useMemo, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ShieldCheck } from "lucide-react"
import { toast } from "sonner"
import { PageContainer } from "@/components/layout/PageContainer"
import { PageHeader } from "@/components/layout/PageHeader"
import { ApprovalCard } from "@/components/approvals/ApprovalCard"
import { EmptyState } from "@/components/feedback/EmptyState"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { ConfirmationDialog } from "@/components/feedback/ConfirmationDialog"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Badge } from "@/components/ui/badge"
import { approvalsApi } from "@/services/api/approvals.api"
import { appointmentsApi } from "@/services/api/scheduling.api"
import { teamApi } from "@/services/api/team.api"
import type { ApprovalCategory } from "@/types"

type TabValue = "all_pending" | ApprovalCategory | "resolved"

export function ApprovalsPage() {
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<TabValue>("all_pending")
  const [rejectTargetId, setRejectTargetId] = useState<string | null>(null)

  const approvalsQuery = useQuery({
    queryKey: ["approvals"],
    queryFn: () => approvalsApi.list(),
  })

  const { data: teamMembers = [] } = useQuery({
    queryKey: ["team"],
    queryFn: teamApi.list,
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["approvals"] })
    queryClient.invalidateQueries({ queryKey: ["appointments"] })
    queryClient.invalidateQueries({ queryKey: ["notifications"] })
    queryClient.invalidateQueries({ queryKey: ["conversations"] })
    queryClient.invalidateQueries({ queryKey: ["leads"] })
    queryClient.invalidateQueries({ queryKey: ["analytics"] })
    queryClient.invalidateQueries({ queryKey: ["activity"] })
  }

  const approveMutation = useMutation({
    mutationFn: ({
      id,
      options,
    }: {
      id: string
      options: { editedResponse?: string; editedSubject?: string; selectedSlotId?: string }
    }) =>
      approvalsApi.approve(id, {
        edited_response: options.editedResponse,
        edited_subject: options.editedSubject,
        selected_slot_id: options.selectedSlotId,
      }),
    onSuccess: (item) => {
      invalidate()
      toast.success(
        item.approval_type === "appointment_booking"
          ? `Booked meeting & generated confirmation email for ${item.customer_name}`
          : item.approval_type === "email_send"
            ? `Confirmation email sent to ${item.customer_name}`
            : `Approved review for ${item.customer_name}`
      )
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Approval failed"),
  })

  const searchAltMutation = useMutation({
    mutationFn: (appointmentId: string) =>
      appointmentsApi.searchSlots(appointmentId, { search_alternative_days: 5 }),
    onSuccess: () => {
      invalidate()
      toast.success("Searched Google Calendar for alternative open slots")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Slot search failed"),
  })

  const regenerateMutation = useMutation({
    mutationFn: (approvalId: string) => approvalsApi.regenerate(approvalId),
    onSuccess: () => {
      invalidate()
      toast.success("Regenerated confirmation email draft")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Regeneration failed"),
  })

  const rejectMutation = useMutation({
    mutationFn: (id: string) => approvalsApi.reject(id, { decision_reason: "Rejected by reviewer" }),
    onSuccess: (item) => {
      invalidate()
      toast.warning(`Rejected approval for ${item.customer_name}`)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Rejection failed"),
  })

  const needsInfoMutation = useMutation({
    mutationFn: (id: string) =>
      approvalsApi.requestMoreInfo(id, { decision_reason: "Needs additional customer clarification" }),
    onSuccess: () => {
      invalidate()
      toast.info("Marked as needing more information")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Update failed"),
  })

  const editMutation = useMutation({
    mutationFn: ({ id, text }: { id: string; text: string }) =>
      approvalsApi.editResponse(id, text),
    onSuccess: () => {
      invalidate()
      toast.success("Suggested response updated")
    },
  })

  const assignMutation = useMutation({
    mutationFn: ({ id, ownerId }: { id: string; ownerId: string }) =>
      approvalsApi.assign(id, ownerId),
    onSuccess: (item) => {
      invalidate()
      toast.success(`Assigned review to ${item.assigned_to_name ?? "team member"}`)
    },
  })

  const approvals = approvalsQuery.data ?? []

  const pendingCounts = useMemo(() => {
    const pending = approvals.filter((a) => a.status === "pending" || a.status === "needs_information")
    return {
      all: pending.length,
      low_confidence: pending.filter((a) => a.approval_type === "low_confidence").length,
      sensitive_request: pending.filter((a) => a.approval_type === "sensitive_request").length,
      complaint: pending.filter((a) => a.approval_type === "complaint").length,
      human_requested: pending.filter((a) => a.approval_type === "human_requested").length,
      action_approval: pending.filter((a) => a.approval_type === "action_approval").length,
      appointment_booking: pending.filter((a) => a.approval_type === "appointment_booking").length,
      email_send: pending.filter((a) => a.approval_type === "email_send").length,
      resolved: approvals.filter((a) => a.status !== "pending" && a.status !== "needs_information").length,
    }
  }, [approvals])

  const visibleRequests = useMemo(() => {
    if (tab === "all_pending") {
      return approvals.filter((a) => a.status === "pending" || a.status === "needs_information")
    }
    if (tab === "resolved") {
      return approvals.filter((a) => a.status !== "pending" && a.status !== "needs_information")
    }
    return approvals.filter(
      (a) => (a.status === "pending" || a.status === "needs_information") && a.approval_type === tab
    )
  }, [approvals, tab])

  return (
    <PageContainer>
      <PageHeader
        title="Approval Center"
        subtitle="Review AI recommendations and control important customer-facing decisions."
        badge={
          <Badge variant="warning">
            <ShieldCheck className="h-3.5 w-3.5" />
            Human-in-the-Loop Gate
          </Badge>
        }
      />

      <Tabs value={tab} onValueChange={(v) => setTab(v as TabValue)}>
        <TabsList className="h-auto w-full justify-start overflow-x-auto">
          <TabsTrigger value="all_pending">All Pending ({pendingCounts.all})</TabsTrigger>
          <TabsTrigger value="low_confidence">
            Low Confidence ({pendingCounts.low_confidence})
          </TabsTrigger>
          <TabsTrigger value="sensitive_request">
            Sensitive Requests ({pendingCounts.sensitive_request})
          </TabsTrigger>
          <TabsTrigger value="complaint">Complaints ({pendingCounts.complaint})</TabsTrigger>
          <TabsTrigger value="human_requested">
            Human Requested ({pendingCounts.human_requested})
          </TabsTrigger>
          <TabsTrigger value="appointment_booking">
            Bookings ({pendingCounts.appointment_booking})
          </TabsTrigger>
          <TabsTrigger value="email_send">
            Email Sends ({pendingCounts.email_send})
          </TabsTrigger>
          <TabsTrigger value="action_approval">
            Action Approval ({pendingCounts.action_approval})
          </TabsTrigger>
          <TabsTrigger value="resolved">Reviewed ({pendingCounts.resolved})</TabsTrigger>
        </TabsList>
      </Tabs>

      {approvalsQuery.isLoading ? (
        <LoadingState rows={4} />
      ) : approvalsQuery.isError ? (
        <ErrorState
          title="Could not load approval queue"
          description={approvalsQuery.error.message}
          onRetry={() => approvalsQuery.refetch()}
        />
      ) : visibleRequests.length === 0 ? (
        <EmptyState
          title="No approval items in this category"
          description="All matching human-in-the-loop review items have been processed."
        />
      ) : (
        <div className="space-y-4">
          {visibleRequests.map((req) => (
            <ApprovalCard
              key={req.id}
              request={req}
              teamMembers={teamMembers}
              onApprove={(id, options) => approveMutation.mutate({ id, options })}
              onReject={(id) => setRejectTargetId(id)}
              onRequestMoreInfo={(id) => needsInfoMutation.mutate(id)}
              onReassign={(id, ownerId) => assignMutation.mutate({ id, ownerId })}
              onUpdateDraft={(id, text) => editMutation.mutate({ id, text })}
              onSearchAlternativeDates={(apptId) => searchAltMutation.mutate(apptId)}
              onRegenerateDraft={(approvalId) => regenerateMutation.mutate(approvalId)}
            />
          ))}
        </div>
      )}

      <ConfirmationDialog
        open={Boolean(rejectTargetId)}
        onOpenChange={(o) => !o && setRejectTargetId(null)}
        title="Reject AI Recommendation"
        description="Rejecting this approval request moves the lead to Nurture and records an immutable audit event."
        confirmLabel="Reject"
        variant="destructive"
        onConfirm={() => {
          if (rejectTargetId) {
            rejectMutation.mutate(rejectTargetId)
            setRejectTargetId(null)
          }
        }}
      />
    </PageContainer>
  )
}
