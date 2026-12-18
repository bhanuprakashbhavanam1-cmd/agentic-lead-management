import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { format } from "date-fns"
import { ChevronDown, ChevronRight, Eye, EyeOff, RotateCcw } from "lucide-react"
import { PageContainer } from "@/components/layout/PageContainer"
import { PageHeader } from "@/components/layout/PageHeader"
import { GlassCard } from "@/components/common/GlassCard"
import { SearchInput } from "@/components/common/SearchInput"
import { FilterDropdown } from "@/components/common/FilterDropdown"
import { DateRangePicker, type DateRangePreset } from "@/components/common/DateRangePicker"
import { EmptyState } from "@/components/feedback/EmptyState"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { activityApi } from "@/services/api/activity.api"

interface ActivityPageProps {
  mode?: "activity" | "audit"
}

export function ActivityPage({ mode = "activity" }: ActivityPageProps) {
  const navigate = useNavigate()
  const [search, setSearch] = useState("")
  const [eventTypeFilter, setEventTypeFilter] = useState("all")
  const [actorFilter, setActorFilter] = useState("all")
  const [dateRange, setDateRange] = useState<DateRangePreset>("30d")
  const [maskPii, setMaskPii] = useState(true)
  const [expandedId, setExpandedId] = useState<string | null>(null)

  const daysNum = dateRange === "7d" ? 7 : dateRange === "90d" ? 90 : dateRange === "all" ? undefined : 30

  const activityQuery = useQuery({
    queryKey: ["activity", { search, eventTypeFilter, actorFilter, daysNum, maskPii }],
    queryFn: () =>
      activityApi.list({
        search: search || undefined,
        event_type: eventTypeFilter,
        actor: actorFilter,
        days: daysNum,
        mask_pii: maskPii,
        page: 1,
        page_size: 100,
      }),
    enabled: mode === "activity",
  })

  const auditQuery = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => activityApi.listAuditLogs({ page: 1, page_size: 100 }),
    enabled: mode === "audit",
  })

  const isLoading = mode === "audit" ? auditQuery.isLoading : activityQuery.isLoading
  const isError = mode === "audit" ? auditQuery.isError : activityQuery.isError

  return (
    <PageContainer>
      <PageHeader
        title={mode === "audit" ? "Audit Logs & Compliance" : "AI Activity & Event History"}
        subtitle={
          mode === "audit"
            ? "Append-only entity mutation trail with correlation IDs."
            : "Searchable event history across AI qualification, routing, and human oversight."
        }
        actions={
          mode === "activity" ? (
            <Button variant="secondary" size="sm" onClick={() => setMaskPii((m) => !m)}>
              {maskPii ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              {maskPii ? "PII Masked" : "PII Visible"}
            </Button>
          ) : undefined
        }
      />

      {mode === "activity" && (
        <GlassCard variant="glass" className="p-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <SearchInput
              value={search}
              onChange={setSearch}
              placeholder="Search Lead code, customer, event, or details..."
              className="w-full sm:w-72"
            />
            <FilterDropdown
              label="Event"
              value={eventTypeFilter}
              onChange={setEventTypeFilter}
              options={[
                { label: "All Events", value: "all" },
                { label: "Lead received", value: "lead_received" },
                { label: "AI qualification", value: "ai_qualification" },
                { label: "Routing decision", value: "routing_decision" },
                { label: "Human approval", value: "human_approval" },
                { label: "Message draft", value: "message_draft_generated" },
                { label: "Message sent", value: "message_sent" },
                { label: "Status changed", value: "status_changed" },
                { label: "System error", value: "system_error" },
                { label: "Workflow completed", value: "workflow_completed" },
              ]}
              className="w-[185px]"
            />
            <FilterDropdown
              label="Actor"
              value={actorFilter}
              onChange={setActorFilter}
              options={[
                { label: "All Actors", value: "all" },
                { label: "AI", value: "AI" },
                { label: "Human", value: "Human" },
                { label: "System", value: "System" },
              ]}
              className="w-[150px]"
            />
            <DateRangePicker value={dateRange} onChange={setDateRange} className="w-[150px]" />
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setSearch("")
                setEventTypeFilter("all")
                setActorFilter("all")
                setDateRange("30d")
              }}
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </Button>
          </div>
        </GlassCard>
      )}

      {isLoading ? (
        <LoadingState rows={6} />
      ) : isError ? (
        <ErrorState
          title="Unable to load logs"
          onRetry={() => (mode === "audit" ? auditQuery.refetch() : activityQuery.refetch())}
        />
      ) : mode === "audit" ? (
        (auditQuery.data?.items ?? []).length === 0 ? (
          <EmptyState title="No audit logs yet" description="Actions on leads, approvals, and settings appear here." />
        ) : (
          <div className="overflow-hidden rounded-[18px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] shadow-[var(--shadow-card)]">
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] bg-[var(--surface-subtle)]/90">
                  <tr className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                    <th className="px-4 py-3">Timestamp</th>
                    <th className="px-4 py-3">Actor</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Entity</th>
                    <th className="px-4 py-3">Correlation ID</th>
                    <th className="px-4 py-3">Changes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {auditQuery.data!.items.map((log) => (
                    <tr key={log.id} className="hover:bg-[var(--surface-subtle)]/65">
                      <td className="whitespace-nowrap px-4 py-3 text-[var(--text-muted)]">
                        {format(new Date(log.created_at), "MMM d, HH:mm:ss")}
                      </td>
                      <td className="px-4 py-3 font-medium text-[var(--text-primary)]">{log.actor_label}</td>
                      <td className="px-4 py-3"><Badge variant="default">{log.action}</Badge></td>
                      <td className="px-4 py-3 font-mono text-[var(--text-secondary)]">
                        {log.entity_type}:{log.entity_id.slice(0, 8)}
                      </td>
                      <td className="px-4 py-3 font-mono text-[var(--text-muted)]">
                        {log.correlation_id?.slice(0, 12) ?? "—"}
                      </td>
                      <td className="max-w-[280px] truncate px-4 py-3 font-mono text-[11px] text-[var(--text-secondary)]">
                        {JSON.stringify(log.new_value ?? log.metadata_json)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : (activityQuery.data?.items ?? []).length === 0 ? (
        <EmptyState
          title="No matching activity events"
          description="Adjust your filters to inspect historical events."
        />
      ) : (
        <div className="overflow-hidden rounded-[18px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] shadow-[var(--shadow-card)]">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--surface-subtle)]/90">
                <tr className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                  <th className="w-8 px-3 py-3" />
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Lead</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Event</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Result</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {activityQuery.data!.items.map((ev) => {
                  const isOpen = expandedId === ev.id
                  return (
                    <>
                      <tr
                        key={ev.id}
                        onClick={() => setExpandedId(isOpen ? null : ev.id)}
                        className="cursor-pointer transition-colors hover:bg-[var(--surface-subtle)]/65"
                      >
                        <td className="px-3 py-3 text-[var(--text-muted)]">
                          {isOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-[var(--text-muted)]">
                          {format(new Date(ev.created_at), "MMM d, HH:mm:ss")}
                        </td>
                        <td
                          className="px-4 py-3 font-mono font-semibold text-[#7167F8] hover:underline"
                          onClick={(e) => {
                            e.stopPropagation()
                            if (ev.lead_id) navigate(`/leads/${ev.lead_id}`)
                          }}
                        >
                          {ev.lead_code ?? "—"}
                        </td>
                        <td className="px-4 py-3">
                          <p className="font-semibold text-[var(--text-primary)]">
                            {ev.customer_name ?? "System"}
                          </p>
                          {ev.customer_email && (
                            <p className="text-[11px] text-[var(--text-muted)]">{ev.customer_email}</p>
                          )}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 font-medium text-[var(--text-primary)]">
                          {ev.event_label}
                        </td>
                        <td className="px-4 py-3">
                          <Badge
                            variant={
                              ev.actor === "AI" ? "default" : ev.actor === "Human" ? "success" : "info"
                            }
                          >
                            {ev.actor}
                          </Badge>
                        </td>
                        <td className="px-4 py-3">
                          <Badge
                            variant={
                              ev.result === "Success"
                                ? "success"
                                : ev.result === "Error"
                                  ? "danger"
                                  : "warning"
                            }
                          >
                            {ev.result}
                          </Badge>
                        </td>
                        <td className="max-w-[280px] truncate px-4 py-3 text-[var(--text-secondary)]">
                          {ev.description}
                        </td>
                      </tr>
                      {isOpen && (
                        <tr key={`${ev.id}-detail`} className="bg-[var(--surface-subtle)]/40">
                          <td colSpan={8} className="px-6 py-4">
                            <div className="grid gap-3 sm:grid-cols-3 text-xs">
                              <div>
                                <p className="font-semibold text-[var(--text-secondary)]">Full Description</p>
                                <p className="mt-1 text-[var(--text-primary)]">{ev.description}</p>
                              </div>
                              <div>
                                <p className="font-semibold text-[var(--text-secondary)]">Model & Prompt Version</p>
                                <p className="mt-1 text-[var(--text-primary)]">
                                  {ev.model_name ?? "Deterministic Rule Engine"}
                                </p>
                                {ev.prompt_version && (
                                  <p className="text-[11px] text-[var(--text-muted)]">
                                    Prompt: {ev.prompt_version}
                                  </p>
                                )}
                              </div>
                              <div>
                                <p className="font-semibold text-[var(--text-secondary)]">Metadata</p>
                                <pre className="mt-1 overflow-x-auto rounded-lg bg-[var(--surface-primary)] p-2 font-mono text-[11px] text-[var(--text-primary)] border border-[var(--border-subtle)]">
                                  {JSON.stringify(ev.metadata_json, null, 2)}
                                </pre>
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </PageContainer>
  )
}
