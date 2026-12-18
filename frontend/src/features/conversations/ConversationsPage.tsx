import { useEffect, useMemo, useState } from "react"
import { useNavigate, useSearchParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { format, formatDistanceToNow } from "date-fns"
import {
  ArrowLeft,
  Calendar,
  CheckCircle2,
  ExternalLink,
  Info,
  MessageSquarePlus,
  ShieldCheck,
  Sparkles,
  Video,
} from "lucide-react"
import { toast } from "sonner"
import { SearchInput } from "@/components/common/SearchInput"
import { SourceBadge } from "@/components/common/SourceBadge"
import { CategoryBadge, StatusBadge } from "@/components/common/StatusBadge"
import { LeadScoreBadge } from "@/components/common/LeadScoreBadge"
import { ConversationMessage } from "@/components/conversations/ConversationMessage"
import { MessageComposer } from "@/components/conversations/MessageComposer"
import { EmptyState } from "@/components/feedback/EmptyState"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { conversationsApi } from "@/services/api/conversations.api"
import { leadsApi } from "@/services/api/leads.api"
import { appointmentsApi, messagesApi } from "@/services/api/scheduling.api"
import type { ActivityEvent, ConversationMessage as MessageItem } from "@/types"
import { cn, getInitials } from "@/lib/utils"

type ConvFilter = "all" | "unread" | "mine" | "Instagram" | "Website"

export function ConversationsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [searchParams] = useSearchParams()

  const [activeId, setActiveId] = useState(searchParams.get("id") ?? "")
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<ConvFilter>("all")
  const [composerText, setComposerText] = useState("")
  const [draftLoaded, setDraftLoaded] = useState(false)
  const [mobilePane, setMobilePane] = useState<"list" | "chat" | "context">("list")
  const [replyOpen, setReplyOpen] = useState(false)
  const [customerReplyText, setCustomerReplyText] = useState("")

  const convsQuery = useQuery({
    queryKey: ["conversations", filter],
    queryFn: () =>
      conversationsApi.list({
        source: filter === "Instagram" || filter === "Website" ? filter : undefined,
        unread_only: filter === "unread",
        assigned_to_me: filter === "mine",
      }),
  })

  const filteredConvs = useMemo(() => {
    const items = convsQuery.data ?? []
    if (!search.trim()) return items
    const q = search.toLowerCase()
    return items.filter(
      (c) =>
        c.customer_name.toLowerCase().includes(q) ||
        (c.company ?? "").toLowerCase().includes(q) ||
        c.last_message_preview.toLowerCase().includes(q)
    )
  }, [convsQuery.data, search])

  const activeConv =
    filteredConvs.find((c) => c.id === activeId) ?? filteredConvs[0]

  const leadQuery = useQuery({
    queryKey: ["lead", activeConv?.lead_id],
    queryFn: () => leadsApi.get(activeConv!.lead_id),
    enabled: Boolean(activeConv?.lead_id),
  })

  const activitiesQuery = useQuery({
    queryKey: ["lead-activities", activeConv?.lead_id],
    queryFn: () => leadsApi.getActivities(activeConv!.lead_id),
    enabled: Boolean(activeConv?.lead_id),
  })

  const apptsQuery = useQuery({
    queryKey: ["appointments", { conversation_id: activeConv?.id }],
    queryFn: () => appointmentsApi.list({ conversation_id: activeConv!.id }),
    enabled: Boolean(activeConv?.id),
  })

  const activeAppointment = (apptsQuery.data ?? [])[0] ?? null

  const invalidateThread = () => {
    queryClient.invalidateQueries({ queryKey: ["conversations"] })
    queryClient.invalidateQueries({ queryKey: ["appointments"] })
    queryClient.invalidateQueries({ queryKey: ["approvals"] })
    queryClient.invalidateQueries({ queryKey: ["notifications"] })
    queryClient.invalidateQueries({ queryKey: ["lead-activities"] })
    queryClient.invalidateQueries({ queryKey: ["activity"] })
    queryClient.invalidateQueries({ queryKey: ["lead"] })
  }

  const selectSlotMutation = useMutation({
    mutationFn: ({ appointmentId, slotId }: { appointmentId: string; slotId: string }) =>
      appointmentsApi.selectSlot(appointmentId, slotId),
    onSuccess: () => {
      invalidateThread()
      toast.success("Slot selected; confirm in Approval Center to book")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Slot selection failed"),
  })

  const approveEmailMutation = useMutation({
    mutationFn: (messageId: string) => messagesApi.approveAndSend(messageId),
    onSuccess: () => {
      invalidateThread()
      toast.success("Confirmation email sent successfully")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Email send failed"),
  })

  const customerReplyMutation = useMutation({
    mutationFn: ({ convId, content }: { convId: string; content: string }) =>
      conversationsApi.recordCustomerReply(convId, { content }),
    onSuccess: (res) => {
      setCustomerReplyText("")
      setReplyOpen(false)
      invalidateThread()
      const triggered = Boolean(res.scheduling?.triggered)
      toast.success(
        triggered
          ? `Customer reply saved · Scheduling workflow: ${String(res.scheduling?.status ?? res.scheduling?.intent ?? "processed")}`
          : "Customer reply saved"
      )
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to record reply"),
  })

  const timelineItems = useMemo(() => {
    const msgs: Array<{ kind: "message"; ts: number; msg: MessageItem }> = (
      activeConv?.messages ?? []
    ).map((m) => ({
      kind: "message",
      ts: new Date(m.created_at).getTime(),
      msg: m,
    }))
    const schedEvents = new Set([
      "scheduling_intent_detected",
      "calendar_availability_checked",
      "calendar_availability_failed",
      "appointment_awaiting_approval",
      "appointment_booked",
      "confirmation_email_ready",
      "email_sent",
      "reschedule_requested",
      "appointment_cancelled",
    ])
    const acts: Array<{ kind: "activity"; ts: number; act: ActivityEvent }> = (
      activitiesQuery.data ?? []
    )
      .filter((a) => schedEvents.has(a.event_type))
      .map((a) => ({
        kind: "activity",
        ts: new Date(a.created_at).getTime(),
        act: a,
      }))
    return [...msgs, ...acts].sort((a, b) => a.ts - b.ts)
  }, [activeConv?.messages, activitiesQuery.data])

  useEffect(() => {
    const paramId = searchParams.get("id")
    if (paramId) {
      setActiveId(paramId)
      setMobilePane("chat")
    }
  }, [searchParams])

  const draftMutation = useMutation({
    mutationFn: (convId: string) => conversationsApi.generateDraft(convId),
    onSuccess: (msg) => {
      setComposerText(msg.content)
      setDraftLoaded(true)
      queryClient.invalidateQueries({ queryKey: ["conversations"] })
      toast.success("AI reply draft generated")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to generate draft"),
  })

  const sendMutation = useMutation({
    mutationFn: ({ convId, content }: { convId: string; content: string }) =>
      conversationsApi.sendMessage(convId, {
        content,
        dispatch_external: false,
        from_ai_draft: draftLoaded,
      }),
    onSuccess: () => {
      setComposerText("")
      setDraftLoaded(false)
      queryClient.invalidateQueries({ queryKey: ["conversations"] })
      queryClient.invalidateQueries({ queryKey: ["activity"] })
      toast.success("Reply saved to conversation")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to send message"),
  })

  const handleSelectConv = (id: string) => {
    setActiveId(id)
    setComposerText("")
    setDraftLoaded(false)
    setMobilePane("chat")
    conversationsApi.markRead(id).then(() => {
      queryClient.invalidateQueries({ queryKey: ["conversations"] })
    })
  }

  const filterTabs: Array<{ key: ConvFilter; label: string }> = [
    { key: "all", label: "All" },
    { key: "unread", label: "Unread" },
    { key: "mine", label: "Assigned to me" },
    { key: "Instagram", label: "Instagram" },
    { key: "Website", label: "Website" },
  ]

  if (convsQuery.isLoading) {
    return (
      <div className="p-6">
        <LoadingState rows={6} />
      </div>
    )
  }

  if (convsQuery.isError) {
    return (
      <div className="p-6">
        <ErrorState
          title="Unable to load conversations"
          description={convsQuery.error.message}
          onRetry={() => convsQuery.refetch()}
        />
      </div>
    )
  }

  const activeLead = leadQuery.data

  return (
    <div className="h-[calc(100vh-5.25rem)] px-3 py-3 sm:px-6 lg:px-8">
      <div className="glass-surface-strong grid h-full grid-cols-1 overflow-hidden rounded-[20px] lg:grid-cols-12">
        {/* Left Column */}
        <section
          className={cn(
            "flex h-full flex-col border-r border-[var(--border-subtle)] lg:col-span-4 xl:col-span-3 overflow-hidden",
            mobilePane !== "list" && "hidden lg:flex"
          )}
        >
          <div className="border-b border-[var(--border-subtle)] p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h1 className="text-base font-semibold text-[var(--text-primary)]">Inbox</h1>
              <span className="rounded-full bg-[#7167F8]/12 px-2 py-0.5 text-[11px] font-semibold text-[#7167F8]">
                {(convsQuery.data ?? []).length} threads
              </span>
            </div>
            <SearchInput value={search} onChange={setSearch} placeholder="Search conversations..." />
            <div className="flex flex-wrap gap-1">
              {filterTabs.map((t) => (
                <button
                  key={t.key}
                  type="button"
                  onClick={() => setFilter(t.key)}
                  className={cn(
                    "rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors cursor-pointer",
                    filter === t.key
                      ? "bg-[#7167F8] text-white"
                      : "bg-[var(--surface-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  )}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1 divide-y divide-[var(--border-subtle)] overflow-y-auto">
            {filteredConvs.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No conversations"
                  description="New inbound leads automatically create a conversation thread."
                />
              </div>
            ) : (
              filteredConvs.map((c) => {
                const isSelected = activeConv?.id === c.id
                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => handleSelectConv(c.id)}
                    className={cn(
                      "flex w-full items-start gap-3 px-4 py-3.5 text-left transition-colors cursor-pointer",
                      isSelected ? "bg-[#7167F8]/10" : "hover:bg-[var(--surface-subtle)]/60"
                    )}
                  >
                    <div className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#7167F8]/85 to-[#A78BFA]/85 text-xs font-semibold text-white">
                      {getInitials(c.customer_name)}
                      {c.unread_count > 0 && (
                        <span className="absolute -right-0.5 -top-0.5 h-3 w-3 rounded-full border-2 border-[var(--surface-primary)] bg-[#E45B65]" />
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <p className="truncate text-sm font-semibold text-[var(--text-primary)]">
                          {c.customer_name}
                        </p>
                        <span className="shrink-0 text-[10px] text-[var(--text-muted)]">
                          {formatDistanceToNow(new Date(c.last_message_at), { addSuffix: false })}
                        </span>
                      </div>
                      <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
                        {c.last_message_preview}
                      </p>
                      <div className="mt-1.5 flex items-center justify-between">
                        <SourceBadge source={c.source} />
                        {c.unread_count > 0 && (
                          <span className="rounded-full bg-[#7167F8] px-1.5 py-0.2 text-[10px] font-semibold text-white">
                            {c.unread_count}
                          </span>
                        )}
                      </div>
                    </div>
                  </button>
                )
              })
            )}
          </div>
        </section>

        {/* Middle Column */}
        <section
          className={cn(
            "flex h-full flex-col bg-[var(--surface-primary)]/45 lg:col-span-8 xl:col-span-6 overflow-hidden",
            mobilePane !== "chat" && "hidden lg:flex"
          )}
        >
          {activeConv ? (
            <>
              <header className="flex items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[var(--surface-primary)]/80 px-4 py-3">
                <div className="flex items-center gap-2.5 min-w-0">
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 lg:hidden"
                    onClick={() => setMobilePane("list")}
                  >
                    <ArrowLeft className="h-4 w-4" />
                  </Button>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <h2 className="truncate text-sm font-semibold text-[var(--text-primary)]">
                        {activeConv.customer_name}
                      </h2>
                      <SourceBadge source={activeConv.source} />
                    </div>
                    <p className="truncate text-xs text-[var(--text-secondary)]">
                      {activeConv.company ?? "Prospect"} · Owner:{" "}
                      {activeConv.assigned_user_name ?? "Unassigned"}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <StatusBadge status={activeConv.status} />
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setReplyOpen(true)}
                  >
                    <MessageSquarePlus className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Customer Reply</span>
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    className="xl:hidden"
                    onClick={() => setMobilePane("context")}
                  >
                    <Info className="h-3.5 w-3.5" />
                    Context
                  </Button>
                </div>
              </header>

              <div className="flex flex-1 flex-col gap-4 overflow-y-auto p-4 sm:p-5">
                {timelineItems.map((entry) =>
                  entry.kind === "message" ? (
                    <ConversationMessage
                      key={`msg-${entry.msg.id}`}
                      message={entry.msg}
                      onUseDraft={(text) => {
                        setComposerText(text)
                        setDraftLoaded(true)
                      }}
                      onApproveAndSendEmail={(msgId) => approveEmailMutation.mutate(msgId)}
                      onOpenApprovals={() => navigate("/approvals")}
                    />
                  ) : (
                    <div
                      key={`act-${entry.act.id}`}
                      className="self-center flex max-w-[90%] items-center gap-2 rounded-full border border-[var(--border-subtle)] bg-[var(--surface-subtle)]/75 px-3.5 py-1 text-[11px] text-[var(--text-secondary)]"
                    >
                      <Sparkles className="h-3 w-3 shrink-0 text-[#7167F8]" />
                      <span className="font-medium text-[var(--text-primary)]">
                        {entry.act.event_label}
                      </span>
                      <span className="hidden sm:inline text-[var(--text-muted)]">
                        · {format(new Date(entry.act.created_at), "HH:mm")}
                      </span>
                    </div>
                  )
                )}

                {activeAppointment && activeAppointment.slots.length > 0 && activeAppointment.status !== "booked" && activeAppointment.status !== "cancelled" && (
                  <div className="rounded-[16px] border border-[#7167F8]/25 bg-[#7167F8]/5 p-4 space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-xs font-semibold text-[#7167F8]">
                        <Calendar className="h-4 w-4" />
                        <span>Google Calendar Available Slots ({activeAppointment.timezone})</span>
                      </div>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => navigate("/approvals")}
                      >
                        <ShieldCheck className="h-3.5 w-3.5" />
                        Open Approval Center
                      </Button>
                    </div>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {activeAppointment.slots.map((slot) => (
                        <button
                          key={slot.id}
                          type="button"
                          onClick={() =>
                            selectSlotMutation.mutate({
                              appointmentId: activeAppointment.id,
                              slotId: slot.id,
                            })
                          }
                          className={cn(
                            "flex items-center justify-between rounded-[11px] border px-3 py-2 text-left text-xs transition-colors cursor-pointer",
                            slot.selected
                              ? "border-[#7167F8] bg-[#7167F8]/14 text-[var(--text-primary)]"
                              : "border-[var(--border-subtle)] bg-[var(--surface-primary)] text-[var(--text-secondary)]"
                          )}
                        >
                          <span>
                            {format(new Date(slot.start_time), "EEE, dd MMM · HH:mm")} –{" "}
                            {format(new Date(slot.end_time), "HH:mm")}
                          </span>
                          {slot.selected && <CheckCircle2 className="h-3.5 w-3.5 text-[#7167F8]" />}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <MessageComposer
                value={composerText}
                onChange={setComposerText}
                onSend={() =>
                  sendMutation.mutate({
                    convId: activeConv.id,
                    content: composerText.trim(),
                  })
                }
                onGenerateAIDraft={() => draftMutation.mutate(activeConv.id)}
                isAIDraftLoaded={draftLoaded}
                disabled={activeConv.opted_out}
                isSending={sendMutation.isPending}
                isDrafting={draftMutation.isPending}
              />
            </>
          ) : (
            <div className="flex h-full items-center justify-center p-6">
              <EmptyState
                title="Select a conversation"
                description="Choose a customer thread from the left to view history and generate AI drafts."
              />
            </div>
          )}
        </section>

        {/* Right Column */}
        <aside
          className={cn(
            "flex h-full flex-col border-l border-[var(--border-subtle)] bg-[var(--surface-primary)]/70 p-4 overflow-y-auto xl:col-span-3",
            mobilePane === "context" ? "flex" : "hidden xl:flex"
          )}
        >
          {activeConv && activeLead ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <Button
                  variant="ghost"
                  size="sm"
                  className="xl:hidden"
                  onClick={() => setMobilePane("chat")}
                >
                  <ArrowLeft className="h-4 w-4" /> Back to Chat
                </Button>
                <span className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Customer Context
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => navigate(`/leads/${activeLead.id}`)}
                >
                  Profile <ExternalLink className="h-3 w-3" />
                </Button>
              </div>

              <div className="rounded-[14px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-semibold text-[var(--text-primary)]">
                      {activeLead.name}
                    </p>
                    <p className="text-xs text-[var(--text-secondary)]">
                      {activeLead.company ?? activeLead.lead_code}
                    </p>
                  </div>
                  <LeadScoreBadge score={activeLead.score} />
                </div>
                <div className="flex items-center gap-2">
                  <CategoryBadge category={activeLead.category} />
                  <StatusBadge status={activeLead.status} />
                </div>
              </div>

              <div className="space-y-2.5 rounded-[14px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3.5 text-xs">
                <div>
                  <span className="text-[var(--text-muted)]">Budget</span>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {activeLead.budget ?? "Not specified"}
                  </p>
                </div>
                <div>
                  <span className="text-[var(--text-muted)]">Timeline</span>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {activeLead.timeline ?? "Flexible"}
                  </p>
                </div>
                <div>
                  <span className="text-[var(--text-muted)]">Assigned Owner</span>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {activeLead.owner_name ?? "Unassigned"}
                  </p>
                </div>
                <div>
                  <span className="text-[var(--text-muted)]">Requirement</span>
                  <p className="mt-0.5 leading-relaxed text-[var(--text-secondary)]">
                    {activeLead.requirement}
                  </p>
                </div>
              </div>

                {activeAppointment && (
                  <div className="rounded-[14px] border border-[#16A37A]/25 bg-[#16A37A]/6 p-3.5 space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 font-semibold text-[#16A37A]">
                        <Calendar className="h-3.5 w-3.5" />
                        Scheduling Status
                      </span>
                      <Badge variant="default" className="text-[10px]">
                        {activeAppointment.status.replace(/_/g, " ")}
                      </Badge>
                    </div>
                    <p className="text-[var(--text-primary)] font-medium">
                      {activeAppointment.requested_date ?? activeAppointment.date_expression ?? "Pending date"}{" "}
                      {activeAppointment.requested_start_time
                        ? `(${activeAppointment.requested_start_time}–${activeAppointment.requested_end_time ?? ""})`
                        : ""}{" "}
                      · {activeAppointment.timezone}
                    </p>
                    {activeAppointment.meeting_url && (
                      <a
                        href={activeAppointment.meeting_url}
                        target="_blank"
                        rel="noreferrer"
                        className="flex items-center gap-1.5 font-medium text-[#7167F8] hover:underline truncate"
                      >
                        <Video className="h-3.5 w-3.5 shrink-0" />
                        <span className="truncate">{activeAppointment.meeting_url}</span>
                      </a>
                    )}
                    {activeAppointment.ai_explanation && (
                      <p className="text-[var(--text-secondary)]">{activeAppointment.ai_explanation}</p>
                    )}
                  </div>
                )}

                <div className="rounded-[14px] border border-[#7167F8]/25 bg-[#7167F8]/7 p-3.5 space-y-2 text-xs">
                <div className="flex items-center gap-1.5 font-semibold text-[#7167F8]">
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>AI Qualification Summary</span>
                </div>
                <p className="leading-relaxed text-[var(--text-primary)]">
                  {activeLead.qualification_reason ?? "Qualification pending."}
                </p>
                {activeLead.recommended_action && (
                  <div className="border-t border-[#7167F8]/20 pt-2">
                    <span className="text-[10px] font-semibold uppercase text-[var(--text-muted)]">
                      Suggested Next Action
                    </span>
                    <p className="mt-0.5 font-medium text-[#7167F8]">
                      {activeLead.recommended_action}
                    </p>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <EmptyState
              title="No context available"
              description="Select a thread to inspect lead intelligence."
            />
          )}
        </aside>
      </div>

      <Dialog open={replyOpen} onOpenChange={setReplyOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Record Incoming Customer Reply</DialogTitle>
          </DialogHeader>
          <div className="space-y-2 py-2">
            <p className="text-xs text-[var(--text-secondary)]">
              Save a customer response (e.g. availability, reschedule, or cancellation) and trigger the LangGraph scheduling pipeline.
            </p>
            <Textarea
              rows={4}
              placeholder="e.g. Saturday 2026-12-19 works for me between 9:00 AM and 5:00 PM Asia/Kolkata (60 minutes). Please schedule a meeting."
              value={customerReplyText}
              onChange={(e) => setCustomerReplyText(e.target.value)}
            />
          </div>
          <DialogFooter>
            <Button variant="secondary" onClick={() => setReplyOpen(false)}>
              Cancel
            </Button>
            <Button
              disabled={!activeConv || !customerReplyText.trim() || customerReplyMutation.isPending}
              onClick={() =>
                activeConv &&
                customerReplyMutation.mutate({
                  convId: activeConv.id,
                  content: customerReplyText.trim(),
                })
              }
            >
              Save & Process Reply
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
