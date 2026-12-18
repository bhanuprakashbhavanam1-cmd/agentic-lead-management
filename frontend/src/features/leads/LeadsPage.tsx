import { useState } from "react"
import { useNavigate, useSearchParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { format } from "date-fns"
import {
  Download,
  Eye,
  MoreHorizontal,
  Pencil,
  Plus,
  RotateCcw,
  Sparkles,
} from "lucide-react"
import { toast } from "sonner"
import { PageContainer } from "@/components/layout/PageContainer"
import { PageHeader } from "@/components/layout/PageHeader"
import { GlassCard } from "@/components/common/GlassCard"
import { SearchInput } from "@/components/common/SearchInput"
import { FilterDropdown } from "@/components/common/FilterDropdown"
import { DateRangePicker, type DateRangePreset } from "@/components/common/DateRangePicker"
import { DataTable, type DataTableColumn } from "@/components/tables/DataTable"
import { CategoryBadge, StatusBadge } from "@/components/common/StatusBadge"
import { SourceBadge } from "@/components/common/SourceBadge"
import { LeadScoreBadge } from "@/components/common/LeadScoreBadge"
import { ConfidenceIndicator } from "@/components/common/ConfidenceIndicator"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { leadsApi } from "@/services/api/leads.api"
import { teamApi } from "@/services/api/team.api"
import type { Lead, LeadStatus } from "@/types"
import { AddLeadModal } from "./AddLeadModal"
import { EditLeadDialog } from "./EditLeadDialog"

const PAGE_SIZE = 10

export function LeadsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [searchParams] = useSearchParams()

  const [search, setSearch] = useState("")
  const [sourceFilter, setSourceFilter] = useState("all")
  const [categoryFilter, setCategoryFilter] = useState(searchParams.get("category") ?? "all")
  const [statusFilter, setStatusFilter] = useState("all")
  const [ownerFilter, setOwnerFilter] = useState("all")
  const [dateRange, setDateRange] = useState<DateRangePreset>("30d")

  const [sortKey, setSortKey] = useState<string>("created_at")
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc")
  const [page, setPage] = useState(1)
  const [selectedIds, setSelectedIds] = useState<string[]>([])

  const [addModalOpen, setAddModalOpen] = useState(false)
  const [editingLead, setEditingLead] = useState<Lead | null>(null)

  const daysNum = dateRange === "7d" ? 7 : dateRange === "90d" ? 90 : dateRange === "all" ? undefined : 30

  const leadsQuery = useQuery({
    queryKey: [
      "leads",
      {
        search,
        source: sourceFilter,
        category: categoryFilter,
        status: statusFilter,
        owner_id: ownerFilter,
        days: daysNum,
        sort_by: sortKey,
        sort_dir: sortDir,
        page,
        page_size: PAGE_SIZE,
      },
    ],
    queryFn: () =>
      leadsApi.list({
        search: search || undefined,
        source: sourceFilter,
        category: categoryFilter,
        status: statusFilter,
        owner_id: ownerFilter !== "all" ? ownerFilter : undefined,
        days: daysNum,
        sort_by: sortKey,
        sort_dir: sortDir,
        page,
        page_size: PAGE_SIZE,
      }),
  })

  const { data: teamMembers = [] } = useQuery({
    queryKey: ["team"],
    queryFn: teamApi.list,
  })

  const invalidateLeadCaches = () => {
    queryClient.invalidateQueries({ queryKey: ["leads"] })
    queryClient.invalidateQueries({ queryKey: ["analytics"] })
    queryClient.invalidateQueries({ queryKey: ["activity"] })
    queryClient.invalidateQueries({ queryKey: ["approvals"] })
  }

  const qualifyMutation = useMutation({
    mutationFn: (id: string) => leadsApi.qualify(id),
    onSuccess: (lead) => {
      invalidateLeadCaches()
      toast.success(`Qualified ${lead.name} (${lead.category.toUpperCase()} · ${lead.score}/100)`)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Qualification failed"),
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: LeadStatus }) =>
      leadsApi.changeStatus(id, status),
    onSuccess: (lead) => {
      invalidateLeadCaches()
      toast.success(`${lead.name} updated to ${lead.status}`)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Status transition rejected"),
  })

  const bulkStatus = async (status: LeadStatus) => {
    const results = await Promise.allSettled(
      selectedIds.map((id) => leadsApi.changeStatus(id, status))
    )
    const okCount = results.filter((r) => r.status === "fulfilled").length
    invalidateLeadCaches()
    toast.success(`Updated ${okCount} of ${selectedIds.length} leads to ${status}`)
    setSelectedIds([])
  }

  const bulkAssign = async (ownerId: string) => {
    await Promise.allSettled(selectedIds.map((id) => leadsApi.assign(id, ownerId)))
    invalidateLeadCaches()
    toast.success(`Assigned ${selectedIds.length} selected leads`)
    setSelectedIds([])
  }

  const handleSort = (key: string) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"))
    } else {
      setSortKey(key)
      setSortDir("desc")
    }
  }

  const clearFilters = () => {
    setSearch("")
    setSourceFilter("all")
    setCategoryFilter("all")
    setStatusFilter("all")
    setOwnerFilter("all")
    setDateRange("30d")
    setPage(1)
  }

  const pagedLeads = leadsQuery.data?.items ?? []
  const totalLeads = leadsQuery.data?.total ?? 0
  const totalPages = leadsQuery.data?.total_pages ?? 1

  const handleExportCsv = () => {
    const headers = [
      "Code",
      "Customer",
      "Company",
      "Email",
      "Source",
      "Category",
      "Score",
      "Confidence",
      "Status",
      "Owner",
      "Budget",
      "Timeline",
      "Created",
    ]
    const rows = pagedLeads.map((l) => [
      l.lead_code,
      l.name,
      l.company ?? "",
      l.email ?? "",
      l.source,
      l.category,
      String(l.score),
      `${Math.round(l.confidence * 100)}%`,
      l.status,
      l.owner_name ?? "",
      l.budget ?? "",
      l.timeline ?? "",
      l.created_at,
    ])
    const csv = [headers, ...rows]
      .map((r) => r.map((cell) => `"${cell.replace(/"/g, '""')}"`).join(","))
      .join("\n")
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" })
    const url = URL.createObjectURL(blob)
    const a = document.createElement("a")
    a.href = url
    a.download = "leadpilot-leads-export.csv"
    a.click()
    URL.revokeObjectURL(url)
    toast.success(`Exported ${pagedLeads.length} leads to CSV`)
  }

  const columns: DataTableColumn<Lead>[] = [
    {
      key: "name",
      header: "Customer",
      sortable: true,
      render: (row) => (
        <div className="min-w-[170px]">
          <p className="font-semibold text-[var(--text-primary)]">{row.name}</p>
          <p className="text-xs text-[var(--text-secondary)]">
            {row.company ?? row.lead_code} {row.email ? `· ${row.email}` : ""}
          </p>
        </div>
      ),
    },
    {
      key: "source",
      header: "Source",
      render: (row) => <SourceBadge source={row.source} />,
    },
    {
      key: "requirement",
      header: "Requirement",
      render: (row) => (
        <p className="max-w-[240px] truncate text-xs text-[var(--text-secondary)]" title={row.requirement}>
          {row.requirement}
        </p>
      ),
    },
    {
      key: "category",
      header: "AI Category",
      sortable: true,
      render: (row) => <CategoryBadge category={row.category} />,
    },
    {
      key: "score",
      header: "Score",
      sortable: true,
      render: (row) => <LeadScoreBadge score={row.score} />,
    },
    {
      key: "confidence",
      header: "Confidence",
      sortable: true,
      render: (row) => <ConfidenceIndicator confidence={row.confidence} />,
    },
    {
      key: "status",
      header: "Status",
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: "owner_name",
      header: "Owner",
      render: (row) => (
        <span className="whitespace-nowrap text-xs font-medium text-[var(--text-primary)]">
          {row.owner_name ?? "Unassigned"}
        </span>
      ),
    },
    {
      key: "created_at",
      header: "Created",
      sortable: true,
      render: (row) => (
        <span className="whitespace-nowrap text-xs text-[var(--text-muted)]">
          {format(new Date(row.created_at), "MMM d, HH:mm")}
        </span>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (row) => (
        <div
          className="flex items-center gap-1"
          onClick={(e) => {
            e.stopPropagation()
          }}
        >
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            onClick={() => navigate(`/leads/${row.id}`)}
            title="View Lead"
          >
            <Eye className="h-3.5 w-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            onClick={() => setEditingLead(row)}
            title="Edit Lead"
          >
            <Pencil className="h-3.5 w-3.5" />
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon" className="h-8 w-8">
                <MoreHorizontal className="h-3.5 w-3.5" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={() => navigate(`/leads/${row.id}`)}>
                <Eye className="h-3.5 w-3.5" /> View Full Profile
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => setEditingLead(row)}>
                <Pencil className="h-3.5 w-3.5" /> Edit Details
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => qualifyMutation.mutate(row.id)}>
                <Sparkles className="h-3.5 w-3.5 text-[#7167F8]" /> Run AI Qualification
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                onClick={() => statusMutation.mutate({ id: row.id, status: "Meeting Booked" })}
              >
                Mark Meeting Booked
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={() => statusMutation.mutate({ id: row.id, status: "Converted" })}
              >
                Mark Converted
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      ),
    },
  ]

  return (
    <PageContainer>
      <PageHeader
        title="Lead Management"
        subtitle="Manage, prioritize, and track all incoming customer opportunities."
        actions={
          <>
            <Button variant="secondary" onClick={handleExportCsv}>
              <Download className="h-4 w-4" />
              Export CSV
            </Button>
            <Button onClick={() => setAddModalOpen(true)}>
              <Plus className="h-4 w-4" />
              Add Lead
            </Button>
          </>
        }
      />

      <GlassCard variant="glass" className="p-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <SearchInput
            value={search}
            onChange={(val) => {
              setSearch(val)
              setPage(1)
            }}
            placeholder="Search customer, company, requirement, or code..."
            className="w-full sm:w-64 lg:w-72"
          />

          <FilterDropdown
            label="Source"
            value={sourceFilter}
            onChange={(v) => {
              setSourceFilter(v)
              setPage(1)
            }}
            options={[
              { label: "All", value: "all" },
              { label: "Instagram", value: "Instagram" },
              { label: "Website", value: "Website" },
            ]}
            className="w-[140px]"
          />

          <FilterDropdown
            label="Category"
            value={categoryFilter}
            onChange={(v) => {
              setCategoryFilter(v)
              setPage(1)
            }}
            options={[
              { label: "All", value: "all" },
              { label: "Hot", value: "hot" },
              { label: "Warm", value: "warm" },
              { label: "Cold", value: "cold" },
            ]}
            className="w-[145px]"
          />

          <FilterDropdown
            label="Status"
            value={statusFilter}
            onChange={(v) => {
              setStatusFilter(v)
              setPage(1)
            }}
            options={[
              { label: "All", value: "all" },
              { label: "New", value: "New" },
              { label: "AI Qualified", value: "AI Qualified" },
              { label: "Pending Approval", value: "Pending Approval" },
              { label: "Follow-up Scheduled", value: "Follow-up Scheduled" },
              { label: "Meeting Booked", value: "Meeting Booked" },
              { label: "Converted", value: "Converted" },
              { label: "Nurture", value: "Nurture" },
              { label: "Archived", value: "Archived" },
            ]}
            className="w-[180px]"
          />

          <FilterDropdown
            label="Owner"
            value={ownerFilter}
            onChange={(v) => {
              setOwnerFilter(v)
              setPage(1)
            }}
            options={[
              { label: "All", value: "all" },
              ...teamMembers.map((m) => ({ label: m.full_name, value: m.id })),
            ]}
            className="w-[165px]"
          />

          <DateRangePicker value={dateRange} onChange={setDateRange} className="w-[145px]" />

          <Button variant="ghost" size="sm" onClick={clearFilters}>
            <RotateCcw className="h-3.5 w-3.5" />
            Clear filters
          </Button>
        </div>

        {selectedIds.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-[12px] border border-[#7167F8]/25 bg-[#7167F8]/8 px-4 py-2.5">
            <span className="text-xs font-semibold text-[#7167F8]">
              {selectedIds.length} lead{selectedIds.length > 1 ? "s" : ""} selected
            </span>
            <div className="flex flex-wrap items-center gap-2">
              {teamMembers.length > 0 && (
                <FilterDropdown
                  label="Assign Owner"
                  value={teamMembers[0].id}
                  onChange={bulkAssign}
                  options={teamMembers.map((m) => ({ label: m.full_name, value: m.id }))}
                  className="h-8 w-[175px] text-xs"
                />
              )}
              <Button size="sm" variant="secondary" onClick={() => bulkStatus("Follow-up Scheduled")}>
                Schedule Follow-up
              </Button>
              <Button size="sm" variant="secondary" onClick={() => bulkStatus("Nurture")}>
                Move to Nurture
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setSelectedIds([])}>
                Clear
              </Button>
            </div>
          </div>
        )}
      </GlassCard>

      {leadsQuery.isLoading ? (
        <LoadingState rows={6} />
      ) : leadsQuery.isError ? (
        <ErrorState
          title="Unable to fetch leads"
          description={leadsQuery.error.message}
          onRetry={() => leadsQuery.refetch()}
        />
      ) : (
        <>
          <DataTable
            data={pagedLeads}
            columns={columns}
            getRowId={(r) => r.id}
            onRowClick={(r) => navigate(`/leads/${r.id}`)}
            selectable
            selectedIds={selectedIds}
            onToggleSelect={(id) =>
              setSelectedIds((prev) =>
                prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
              )
            }
            onToggleSelectAll={() => {
              const pageIds = pagedLeads.map((l) => l.id)
              const allPageSelected = pageIds.every((id) => selectedIds.includes(id))
              if (allPageSelected) {
                setSelectedIds((prev) => prev.filter((id) => !pageIds.includes(id)))
              } else {
                setSelectedIds((prev) => Array.from(new Set([...prev, ...pageIds])))
              }
            }}
            sortKey={sortKey}
            sortDir={sortDir}
            onSort={handleSort}
          />

          <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-[var(--text-secondary)]">
            <p>
              Showing{" "}
              <span className="font-semibold text-[var(--text-primary)]">
                {totalLeads === 0 ? 0 : (page - 1) * PAGE_SIZE + 1}–
                {Math.min(page * PAGE_SIZE, totalLeads)}
              </span>{" "}
              of <span className="font-semibold text-[var(--text-primary)]">{totalLeads}</span> leads
            </p>
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <span className="px-2 font-medium text-[var(--text-primary)]">
                Page {page} of {totalPages}
              </span>
              <Button
                variant="secondary"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}

      <AddLeadModal open={addModalOpen} onOpenChange={setAddModalOpen} />
      <EditLeadDialog
        lead={editingLead}
        open={Boolean(editingLead)}
        onOpenChange={(o) => !o && setEditingLead(null)}
      />
    </PageContainer>
  )
}
