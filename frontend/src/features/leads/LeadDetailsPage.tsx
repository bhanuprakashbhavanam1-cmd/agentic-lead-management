import { useState } from "react"
import { useNavigate, useParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { format } from "date-fns"
import {
  ArrowLeft,
  Building2,
  CalendarClock,
  DollarSign,
  Globe,
  Mail,
  MapPin,
  MessageSquare,
  MoreHorizontal,
  Pencil,
  Phone,
  Plus,
  Sparkles,
  Trash2,
  UserCheck,
  Users,
} from "lucide-react"
import { toast } from "sonner"
import { PageContainer } from "@/components/layout/PageContainer"
import { GlassCard } from "@/components/common/GlassCard"
import { CategoryBadge, StatusBadge } from "@/components/common/StatusBadge"
import { SourceBadge } from "@/components/common/SourceBadge"
import { LeadScoreBadge } from "@/components/common/LeadScoreBadge"
import { AIInsightCard } from "@/components/common/AIInsightCard"
import { ActivityTimeline } from "@/components/common/ActivityTimeline"
import { FilterDropdown } from "@/components/common/FilterDropdown"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { leadsApi } from "@/services/api/leads.api"
import { teamApi } from "@/services/api/team.api"
import type { LeadStatus } from "@/types"
import { EditLeadDialog } from "./EditLeadDialog"

const statusOptions: LeadStatus[] = [
  "New",
  "AI Qualified",
  "Pending Approval",
  "Follow-up Scheduled",
  "Meeting Booked",
  "Converted",
  "Nurture",
  "Archived",
]

export function LeadDetailsPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const [editOpen, setEditOpen] = useState(false)
  const [newNote, setNewNote] = useState("")
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null)
  const [editingNoteText, setEditingNoteText] = useState("")

  const leadQuery = useQuery({
    queryKey: ["lead", id],
    queryFn: () => leadsApi.get(id!),
    enabled: Boolean(id),
  })

  const activitiesQuery = useQuery({
    queryKey: ["lead", id, "activities"],
    queryFn: () => leadsApi.getActivities(id!),
    enabled: Boolean(id),
  })

  const conversationsQuery = useQuery({
    queryKey: ["lead", id, "conversations"],
    queryFn: () => leadsApi.getConversations(id!),
    enabled: Boolean(id),
  })

  const { data: teamMembers = [] } = useQuery({
    queryKey: ["team"],
    queryFn: teamApi.list,
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["lead", id] })
    queryClient.invalidateQueries({ queryKey: ["lead", id, "activities"] })
    queryClient.invalidateQueries({ queryKey: ["leads"] })
    queryClient.invalidateQueries({ queryKey: ["analytics"] })
    queryClient.invalidateQueries({ queryKey: ["approvals"] })
  }

  const assignMutation = useMutation({
    mutationFn: (ownerId: string) => leadsApi.assign(id!, ownerId),
    onSuccess: (updated) => {
      invalidate()
      toast.success(`Assigned lead to ${updated.owner_name ?? "team member"}`)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Assignment failed"),
  })

  const statusMutation = useMutation({
    mutationFn: (status: LeadStatus) => leadsApi.changeStatus(id!, status),
    onSuccess: (updated) => {
      invalidate()
      toast.success(`Status updated to ${updated.status}`)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Invalid status transition"),
  })

  const qualifyMutation = useMutation({
    mutationFn: () => leadsApi.qualify(id!),
    onSuccess: () => {
      invalidate()
      toast.success("AI qualification & scoring updated")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Qualification failed"),
  })

  const addNoteMutation = useMutation({
    mutationFn: (content: string) => leadsApi.addNote(id!, content),
    onSuccess: () => {
      setNewNote("")
      invalidate()
      toast.success("Internal note added")
    },
  })

  const editNoteMutation = useMutation({
    mutationFn: ({ noteId, content }: { noteId: string; content: string }) =>
      leadsApi.editNote(id!, noteId, content),
    onSuccess: () => {
      setEditingNoteId(null)
      setEditingNoteText("")
      invalidate()
      toast.success("Note updated")
    },
  })

  const deleteNoteMutation = useMutation({
    mutationFn: (noteId: string) => leadsApi.deleteNote(id!, noteId),
    onSuccess: () => {
      invalidate()
      toast.success("Note deleted")
    },
  })

  if (leadQuery.isLoading) {
    return (
      <PageContainer>
        <LoadingState rows={5} />
      </PageContainer>
    )
  }

  if (leadQuery.isError || !leadQuery.data) {
    return (
      <PageContainer>
        <ErrorState
          title="Could not load lead profile"
          description={leadQuery.error?.message ?? "Lead record was not found."}
          onRetry={() => leadQuery.refetch()}
        />
      </PageContainer>
    )
  }

  const lead = leadQuery.data
  const linkedConv = conversationsQuery.data?.[0]

  return (
    <PageContainer>
      <div className="flex items-center justify-between gap-2">
        <Button variant="ghost" size="sm" onClick={() => navigate("/leads")}>
          <ArrowLeft className="h-4 w-4" />
          Back to Leads
        </Button>
        <span className="text-xs font-medium text-[var(--text-muted)]">
          Lead Code: {lead.lead_code}
        </span>
      </div>

      <GlassCard variant="glass" className="p-5 sm:p-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-2.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-2xl">
                {lead.name}
              </h1>
              <CategoryBadge category={lead.category} />
              <LeadScoreBadge score={lead.score} size="md" />
              <StatusBadge status={lead.status} />
            </div>

            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-[var(--text-secondary)]">
              {lead.company && (
                <span className="inline-flex items-center gap-1.5 font-medium text-[var(--text-primary)]">
                  <Building2 className="h-3.5 w-3.5 text-[#7167F8]" />
                  {lead.company}
                </span>
              )}
              {lead.email && (
                <span className="inline-flex items-center gap-1.5">
                  <Mail className="h-3.5 w-3.5" />
                  {lead.email}
                </span>
              )}
              {lead.phone && (
                <span className="inline-flex items-center gap-1.5">
                  <Phone className="h-3.5 w-3.5" />
                  {lead.phone}
                </span>
              )}
              <SourceBadge source={lead.source} />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {teamMembers.length > 0 && (
              <FilterDropdown
                label="Owner"
                value={lead.owner_id ?? teamMembers[0].id}
                onChange={(ownerId) => assignMutation.mutate(ownerId)}
                options={teamMembers.map((m) => ({ label: m.full_name, value: m.id }))}
                className="w-[180px]"
              />
            )}

            <FilterDropdown
              label="Status"
              value={lead.status}
              onChange={(status) => statusMutation.mutate(status as LeadStatus)}
              options={statusOptions.map((s) => ({ label: s, value: s }))}
              className="w-[195px]"
            />

            <Button variant="secondary" onClick={() => setEditOpen(true)}>
              <Pencil className="h-3.5 w-3.5" />
              Edit Lead
            </Button>

            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="secondary" size="icon">
                  <MoreHorizontal className="h-4 w-4" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                {linkedConv && (
                  <DropdownMenuItem onClick={() => navigate(`/conversations?id=${linkedConv.id}`)}>
                    <MessageSquare className="h-4 w-4" />
                    Open Conversation
                  </DropdownMenuItem>
                )}
                <DropdownMenuItem onClick={() => qualifyMutation.mutate()}>
                  <Sparkles className="h-4 w-4 text-[#7167F8]" />
                  Re-run AI Qualification
                </DropdownMenuItem>
                <DropdownMenuItem
                  onClick={() => {
                    navigator.clipboard?.writeText(lead.id)
                    toast.success("Copied lead UUID")
                  }}
                >
                  Copy Lead ID
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </GlassCard>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="space-y-6 xl:col-span-7">
          <AIInsightCard
            lead={lead}
            onReEvaluate={() => qualifyMutation.mutate()}
            isReEvaluating={qualifyMutation.isPending}
          />

          <GlassCard variant="solid" className="p-5">
            <div className="mb-4">
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Activity Timeline
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Chronological log of AI processing and human actions
              </p>
            </div>
            <ActivityTimeline events={activitiesQuery.data ?? []} />
          </GlassCard>
        </div>

        <div className="space-y-6 xl:col-span-5">
          <GlassCard variant="solid" className="p-5 space-y-4">
            <div>
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Lead Information
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Structured commercial & project scope details
              </p>
            </div>

            <div className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-subtle)]/50 p-3.5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Customer Requirement
              </p>
              <p className="mt-1 text-sm leading-relaxed text-[var(--text-primary)]">
                {lead.requirement}
              </p>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
              <div className="flex items-start gap-2.5 rounded-[12px] border border-[var(--border-subtle)] p-3">
                <DollarSign className="mt-0.5 h-4 w-4 text-[#16A37A]" />
                <div>
                  <p className="text-[var(--text-muted)]">Budget</p>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {lead.budget ?? "Not specified"}
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5 rounded-[12px] border border-[var(--border-subtle)] p-3">
                <CalendarClock className="mt-0.5 h-4 w-4 text-[#7167F8]" />
                <div>
                  <p className="text-[var(--text-muted)]">Timeline</p>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {lead.timeline ?? "Flexible"}
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5 rounded-[12px] border border-[var(--border-subtle)] p-3">
                <UserCheck className="mt-0.5 h-4 w-4 text-[#5595E8]" />
                <div>
                  <p className="text-[var(--text-muted)]">Decision-maker Status</p>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {lead.decision_maker_status}
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5 rounded-[12px] border border-[var(--border-subtle)] p-3">
                <Users className="mt-0.5 h-4 w-4 text-[#E9A23B]" />
                <div>
                  <p className="text-[var(--text-muted)]">Company Size & Industry</p>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {lead.company_size ?? "—"} · {lead.industry ?? "—"}
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5 rounded-[12px] border border-[var(--border-subtle)] p-3">
                <MapPin className="mt-0.5 h-4 w-4 text-[#E45B65]" />
                <div>
                  <p className="text-[var(--text-muted)]">Location</p>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {lead.location ?? "Remote"}
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5 rounded-[12px] border border-[var(--border-subtle)] p-3">
                <Globe className="mt-0.5 h-4 w-4 text-[#7167F8]" />
                <div>
                  <p className="text-[var(--text-muted)]">Preferred Channel</p>
                  <p className="font-semibold text-[var(--text-primary)]">
                    {lead.preferred_channel}
                  </p>
                </div>
              </div>
            </div>
          </GlassCard>

          <GlassCard variant="solid" className="p-5 space-y-4">
            <div>
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Notes & Internal Comments
              </h2>
              <p className="text-xs text-[var(--text-secondary)]">
                Persisted team collaboration notes
              </p>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (newNote.trim()) addNoteMutation.mutate(newNote.trim())
              }}
              className="space-y-2.5"
            >
              <Textarea
                value={newNote}
                onChange={(e) => setNewNote(e.target.value)}
                placeholder="Add an internal note..."
                className="min-h-[76px]"
              />
              <div className="flex justify-end">
                <Button
                  type="submit"
                  size="sm"
                  disabled={!newNote.trim() || addNoteMutation.isPending}
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Note
                </Button>
              </div>
            </form>

            <div className="space-y-2.5">
              {lead.notes.length === 0 ? (
                <p className="rounded-[12px] border border-dashed border-[var(--border-subtle)] py-6 text-center text-xs text-[var(--text-muted)]">
                  No internal notes yet.
                </p>
              ) : (
                lead.notes.map((note) => (
                  <div
                    key={note.id}
                    className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-subtle)]/40 p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[var(--text-primary)]">
                        {note.author_name}
                      </span>
                      <div className="flex items-center gap-1">
                        <span className="text-[10px] text-[var(--text-muted)]">
                          {format(new Date(note.created_at), "MMM d, HH:mm")}
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingNoteId(note.id)
                            setEditingNoteText(note.content)
                          }}
                          className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--surface-primary)] cursor-pointer"
                        >
                          <Pencil className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          onClick={() => deleteNoteMutation.mutate(note.id)}
                          className="rounded p-1 text-[var(--text-secondary)] hover:bg-[var(--surface-primary)] hover:text-[#E45B65] cursor-pointer"
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                      </div>
                    </div>

                    {editingNoteId === note.id ? (
                      <div className="mt-2 space-y-2">
                        <Textarea
                          value={editingNoteText}
                          onChange={(e) => setEditingNoteText(e.target.value)}
                          className="min-h-[64px] text-xs"
                        />
                        <div className="flex justify-end gap-2">
                          <Button size="sm" variant="ghost" onClick={() => setEditingNoteId(null)}>
                            Cancel
                          </Button>
                          <Button
                            size="sm"
                            onClick={() =>
                              editNoteMutation.mutate({
                                noteId: note.id,
                                content: editingNoteText.trim(),
                              })
                            }
                          >
                            Save
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                        {note.content}
                      </p>
                    )}
                  </div>
                ))
              )}
            </div>
          </GlassCard>
        </div>
      </div>

      <EditLeadDialog lead={lead} open={editOpen} onOpenChange={setEditOpen} />
    </PageContainer>
  )
}
