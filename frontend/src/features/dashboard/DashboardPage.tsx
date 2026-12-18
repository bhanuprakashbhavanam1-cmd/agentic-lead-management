import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { formatDistanceToNow } from "date-fns"
import {
  Activity,
  ArrowRight,
  Clock,
  Flame,
  Plus,
  ShieldAlert,
  Snowflake,
  Sparkles,
  Sun,
  TrendingUp,
  Users,
} from "lucide-react"
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"
import { PageContainer } from "@/components/layout/PageContainer"
import { PageHeader } from "@/components/layout/PageHeader"
import { MetricCard } from "@/components/common/MetricCard"
import { GlassCard } from "@/components/common/GlassCard"
import { ChartContainer } from "@/components/charts/ChartContainer"
import { DateRangePicker, type DateRangePreset } from "@/components/common/DateRangePicker"
import { FilterDropdown } from "@/components/common/FilterDropdown"
import { CategoryBadge, StatusBadge } from "@/components/common/StatusBadge"
import { SourceBadge } from "@/components/common/SourceBadge"
import { LeadScoreBadge } from "@/components/common/LeadScoreBadge"
import { ConfidenceIndicator } from "@/components/common/ConfidenceIndicator"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { EmptyState } from "@/components/feedback/EmptyState"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { AddLeadModal } from "@/features/leads/AddLeadModal"
import { useAuthStore } from "@/stores/authStore"
import { analyticsApi } from "@/services/api/analytics.api"
import { leadsApi } from "@/services/api/leads.api"
import { approvalsApi } from "@/services/api/approvals.api"
import { activityApi } from "@/services/api/activity.api"

export function DashboardPage() {
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const [dateRange, setDateRange] = useState<DateRangePreset>("30d")
  const [periodGranularity, setPeriodGranularity] = useState("daily")
  const [addModalOpen, setAddModalOpen] = useState(false)

  const daysNum = dateRange === "7d" ? 7 : dateRange === "90d" ? 90 : dateRange === "all" ? 365 : 30

  const overviewQuery = useQuery({
    queryKey: ["analytics", "overview"],
    queryFn: analyticsApi.overview,
  })
  const trendQuery = useQuery({
    queryKey: ["analytics", "leads-over-time", daysNum],
    queryFn: () => analyticsApi.leadsOverTime(daysNum),
  })
  const distQuery = useQuery({
    queryKey: ["analytics", "qualification-distribution"],
    queryFn: analyticsApi.qualificationDistribution,
  })
  const funnelQuery = useQuery({
    queryKey: ["analytics", "conversion-funnel"],
    queryFn: analyticsApi.conversionFunnel,
  })
  const sourceQuery = useQuery({
    queryKey: ["analytics", "source-performance"],
    queryFn: analyticsApi.sourcePerformance,
  })
  const recentLeadsQuery = useQuery({
    queryKey: ["leads", { page: 1, page_size: 6 }],
    queryFn: () => leadsApi.list({ page: 1, page_size: 6 }),
  })
  const pendingApprovalsQuery = useQuery({
    queryKey: ["approvals", { status: "pending" }],
    queryFn: () => approvalsApi.list({ status: "pending" }),
  })
  const activityQuery = useQuery({
    queryKey: ["activity", { page: 1, page_size: 6 }],
    queryFn: () => activityApi.list({ page: 1, page_size: 6 }),
  })

  const firstName = user?.full_name?.split(" ")[0] ?? "Alex"
  const ov = overviewQuery.data

  if (overviewQuery.isError) {
    return (
      <PageContainer>
        <ErrorState
          title="Could not load dashboard metrics"
          description={overviewQuery.error.message}
          onRetry={() => overviewQuery.refetch()}
        />
      </PageContainer>
    )
  }

  return (
    <PageContainer>
      <PageHeader
        title={`Good morning, ${firstName}`}
        subtitle="Here's what's happening with your lead pipeline today."
        actions={
          <>
            <DateRangePicker value={dateRange} onChange={setDateRange} />
            <FilterDropdown
              value={periodGranularity}
              onChange={setPeriodGranularity}
              options={[
                { label: "Daily View", value: "daily" },
                { label: "Weekly Rollup", value: "weekly" },
                { label: "Monthly View", value: "monthly" },
              ]}
              className="w-[140px]"
            />
            <Button onClick={() => setAddModalOpen(true)}>
              <Plus className="h-4 w-4" />
              Add New Lead
            </Button>
          </>
        }
      />

      {overviewQuery.isLoading || !ov ? (
        <LoadingState rows={2} />
      ) : (
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
          <MetricCard
            title="Total Leads"
            value={ov.total_leads.toLocaleString()}
            change="Live DB"
            trend="up"
            comparisonLabel="all channels"
            icon={Users}
            accentColor="violet"
            onClick={() => navigate("/leads")}
          />
          <MetricCard
            title="Hot Leads"
            value={ov.hot_leads.toLocaleString()}
            change="Score ≥ 75"
            trend="up"
            comparisonLabel="priority tier"
            icon={Flame}
            accentColor="danger"
            onClick={() => navigate("/leads?category=hot")}
          />
          <MetricCard
            title="Warm Leads"
            value={ov.warm_leads.toLocaleString()}
            change="Score 52–74"
            trend="up"
            comparisonLabel="discovery tier"
            icon={Sun}
            accentColor="warning"
            onClick={() => navigate("/leads?category=warm")}
          />
          <MetricCard
            title="Cold Leads"
            value={ov.cold_leads.toLocaleString()}
            change="Score < 52"
            trend="neutral"
            comparisonLabel="nurture tier"
            icon={Snowflake}
            accentColor="info"
            onClick={() => navigate("/leads?category=cold")}
          />
          <MetricCard
            title="Pending Approvals"
            value={ov.pending_approvals}
            change={ov.pending_approvals > 0 ? "Action needed" : "Clear"}
            trend="neutral"
            comparisonLabel="human queue"
            icon={ShieldAlert}
            accentColor="warning"
            onClick={() => navigate("/approvals")}
          />
          <MetricCard
            title="Conversion Rate"
            value={`${ov.conversion_rate}%`}
            change={`${ov.converted_leads} won`}
            trend="up"
            comparisonLabel="lead to customer"
            icon={TrendingUp}
            accentColor="success"
            onClick={() => navigate("/analytics")}
          />
        </section>
      )}

      <section className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <ChartContainer
          title="Lead Acquisition Trend"
          subtitle="Inbound enquiries over the selected period by channel"
          className="lg:col-span-8"
          action={<Badge variant="secondary">Instagram vs Website</Badge>}
        >
          {(trendQuery.data ?? []).length === 0 ? (
            <EmptyState
              title="No acquisition records yet"
              description="Add a lead or receive a webhook to populate the trend chart."
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendQuery.data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--surface-primary)",
                    borderColor: "var(--border-subtle)",
                    borderRadius: 12,
                    fontSize: 12,
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="website" name="Website" stroke="#7167F8" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="instagram" name="Instagram" stroke="#E45B65" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </ChartContainer>

        <ChartContainer
          title="Lead Qualification Distribution"
          subtitle="AI classification split across pipeline"
          className="lg:col-span-4"
        >
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={distQuery.data ?? []}
                cx="50%"
                cy="46%"
                innerRadius={58}
                outerRadius={86}
                paddingAngle={4}
                dataKey="value"
              >
                {(distQuery.data ?? []).map((entry) => (
                  <Cell key={entry.name} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--surface-primary)",
                  borderColor: "var(--border-subtle)",
                  borderRadius: 12,
                  fontSize: 12,
                }}
              />
              <Legend wrapperStyle={{ fontSize: 12 }} />
            </PieChart>
          </ResponsiveContainer>
        </ChartContainer>

        <ChartContainer
          title="Lead Conversion Funnel"
          subtitle="Progression from initial capture to converted customer"
          className="lg:col-span-7"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={funnelQuery.data ?? []}
              layout="vertical"
              margin={{ top: 4, right: 24, left: 24, bottom: 0 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" horizontal={false} />
              <XAxis type="number" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="stage" width={130} tick={{ fontSize: 11, fill: "var(--text-primary)" }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--surface-primary)",
                  borderColor: "var(--border-subtle)",
                  borderRadius: 12,
                  fontSize: 12,
                }}
              />
              <Bar dataKey="count" name="Leads" radius={[0, 8, 8, 0]} barSize={22}>
                {(funnelQuery.data ?? []).map((entry) => (
                  <Cell key={entry.stage} fill={entry.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartContainer>

        <ChartContainer
          title="Lead Source Performance"
          subtitle="Instagram vs Website lead volume, qualification, and conversion"
          className="lg:col-span-5"
        >
          <div className="flex h-full flex-col justify-between gap-3">
            <div className="h-[175px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={sourceQuery.data ?? []} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
                  <XAxis dataKey="source" tick={{ fontSize: 12, fill: "var(--text-primary)" }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--surface-primary)",
                      borderColor: "var(--border-subtle)",
                      borderRadius: 12,
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="total_leads" name="Total Leads" fill="#7167F8" radius={[6, 6, 0, 0]} barSize={28} />
                  <Bar dataKey="qualified_leads" name="Qualified" fill="#16A37A" radius={[6, 6, 0, 0]} barSize={28} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {(sourceQuery.data ?? []).map((s) => (
                <div
                  key={s.source}
                  className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] px-3 py-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[var(--text-primary)]">{s.source}</span>
                    <span className="text-xs font-semibold text-[#16A37A]">{s.conversion_rate}% conv.</span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">
                    Avg AI Score: {s.avg_score}/100
                  </p>
                </div>
              ))}
            </div>
          </div>
        </ChartContainer>
      </section>

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <GlassCard variant="solid" className="xl:col-span-7 p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">Recent Leads</h3>
              <p className="text-xs text-[var(--text-secondary)]">
                Latest inbound enquiries persisted in PostgreSQL
              </p>
            </div>
            <Button variant="ghost" size="sm" onClick={() => navigate("/leads")}>
              View all
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </div>

          {recentLeadsQuery.isLoading ? (
            <LoadingState rows={4} />
          ) : (recentLeadsQuery.data?.items ?? []).length === 0 ? (
            <EmptyState
              title="No leads yet"
              description="Create your first lead or submit a website/Instagram webhook."
              actionLabel="Add New Lead"
              onAction={() => setAddModalOpen(true)}
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                    <th className="pb-2.5 font-medium">Customer</th>
                    <th className="pb-2.5 font-medium">Source</th>
                    <th className="pb-2.5 font-medium">Requirement</th>
                    <th className="pb-2.5 font-medium">AI</th>
                    <th className="pb-2.5 font-medium">Score</th>
                    <th className="pb-2.5 font-medium">Status</th>
                    <th className="pb-2.5 font-medium text-right">Received</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {recentLeadsQuery.data!.items.map((lead) => (
                    <tr
                      key={lead.id}
                      onClick={() => navigate(`/leads/${lead.id}`)}
                      className="cursor-pointer transition-colors hover:bg-[var(--surface-subtle)]/60"
                    >
                      <td className="py-3 pr-3">
                        <p className="font-semibold text-[var(--text-primary)]">{lead.name}</p>
                        <p className="text-[11px] text-[var(--text-secondary)]">
                          {lead.company ?? lead.lead_code}
                        </p>
                      </td>
                      <td className="py-3 pr-3">
                        <SourceBadge source={lead.source} />
                      </td>
                      <td className="max-w-[200px] truncate py-3 pr-3 text-[var(--text-secondary)]">
                        {lead.requirement}
                      </td>
                      <td className="py-3 pr-3">
                        <CategoryBadge category={lead.category} />
                      </td>
                      <td className="py-3 pr-3">
                        <LeadScoreBadge score={lead.score} />
                      </td>
                      <td className="py-3 pr-3">
                        <StatusBadge status={lead.status} />
                      </td>
                      <td className="whitespace-nowrap py-3 text-right text-[11px] text-[var(--text-muted)]">
                        {formatDistanceToNow(new Date(lead.created_at), { addSuffix: true })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </GlassCard>

        <div className="space-y-5 xl:col-span-5">
          <GlassCard variant="glass" className="p-5">
            <div className="mb-3.5 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-[#E9A23B]" />
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  Pending Human Approvals
                </h3>
              </div>
              <Button variant="ghost" size="sm" onClick={() => navigate("/approvals")}>
                Queue ({(pendingApprovalsQuery.data ?? []).length})
              </Button>
            </div>

            <div className="space-y-2.5">
              {(pendingApprovalsQuery.data ?? []).length === 0 ? (
                <p className="py-4 text-center text-xs text-[var(--text-muted)]">
                  No pending approvals right now.
                </p>
              ) : (
                pendingApprovalsQuery.data!.slice(0, 4).map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between gap-3 rounded-[13px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <p className="truncate text-xs font-semibold text-[var(--text-primary)]">
                          {item.customer_name}
                        </p>
                        {item.company && (
                          <span className="text-[11px] text-[var(--text-muted)]">
                            · {item.company}
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 truncate text-[11px] text-[var(--text-secondary)]">
                        {item.reason}
                      </p>
                      <div className="mt-1.5 flex items-center gap-2">
                        <span className="text-[10px] text-[var(--text-muted)]">AI Confidence:</span>
                        <ConfidenceIndicator confidence={item.confidence} />
                      </div>
                    </div>
                    <Button size="sm" variant="secondary" onClick={() => navigate("/approvals")}>
                      Review
                    </Button>
                  </div>
                ))
              )}
            </div>
          </GlassCard>

          <GlassCard variant="glass" className="p-5">
            <div className="mb-3.5 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#7167F8]" />
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  AI Activity Feed
                </h3>
              </div>
              <Button variant="ghost" size="sm" onClick={() => navigate("/activity")}>
                All logs
              </Button>
            </div>

            <div className="space-y-2.5">
              {(activityQuery.data?.items ?? []).slice(0, 6).map((ev) => (
                <div
                  key={ev.id}
                  onClick={() => ev.lead_id && navigate(`/leads/${ev.lead_id}`)}
                  className="flex items-start gap-2.5 rounded-[12px] border border-[var(--border-subtle)]/70 bg-[var(--surface-primary)]/85 p-2.5 cursor-pointer hover:border-[#7167F8]/35 transition-colors"
                >
                  <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-[#7167F8]/10 text-[#7167F8]">
                    <Activity className="h-3.5 w-3.5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-xs font-medium text-[var(--text-primary)]">
                        {ev.event_label}
                      </p>
                      <span className="flex shrink-0 items-center gap-1 text-[10px] text-[var(--text-muted)]">
                        <Clock className="h-2.5 w-2.5" />
                        {formatDistanceToNow(new Date(ev.created_at), { addSuffix: true })}
                      </span>
                    </div>
                    <p className="truncate text-[11px] text-[var(--text-secondary)]">
                      {ev.customer_name ? `${ev.customer_name} — ` : ""}
                      {ev.description}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </GlassCard>
        </div>
      </section>

      <AddLeadModal open={addModalOpen} onOpenChange={setAddModalOpen} />
    </PageContainer>
  )
}
