import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { CalendarCheck, Clock, Sparkles, TrendingUp } from "lucide-react"
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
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
import { ChartContainer } from "@/components/charts/ChartContainer"
import { DateRangePicker, type DateRangePreset } from "@/components/common/DateRangePicker"
import { GlassCard } from "@/components/common/GlassCard"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { analyticsApi } from "@/services/api/analytics.api"

export function AnalyticsPage() {
  const [dateRange, setDateRange] = useState<DateRangePreset>("30d")
  const days = dateRange === "7d" ? 7 : dateRange === "90d" ? 90 : dateRange === "all" ? 365 : 30

  const overviewQuery = useQuery({
    queryKey: ["analytics", "overview"],
    queryFn: analyticsApi.overview,
  })
  const trendQuery = useQuery({
    queryKey: ["analytics", "leads-over-time", days],
    queryFn: () => analyticsApi.leadsOverTime(days),
  })
  const distQuery = useQuery({
    queryKey: ["analytics", "qualification-distribution"],
    queryFn: analyticsApi.qualificationDistribution,
  })
  const confQuery = useQuery({
    queryKey: ["analytics", "confidence-distribution"],
    queryFn: analyticsApi.confidenceDistribution,
  })
  const followUpQuery = useQuery({
    queryKey: ["analytics", "followup-performance"],
    queryFn: analyticsApi.followupPerformance,
  })
  const ownerQuery = useQuery({
    queryKey: ["analytics", "owner-performance"],
    queryFn: analyticsApi.ownerPerformance,
  })
  const sourceQuery = useQuery({
    queryKey: ["analytics", "source-performance"],
    queryFn: analyticsApi.sourcePerformance,
  })

  if (overviewQuery.isLoading) {
    return (
      <PageContainer>
        <LoadingState rows={5} />
      </PageContainer>
    )
  }

  if (overviewQuery.isError || !overviewQuery.data) {
    return (
      <PageContainer>
        <ErrorState
          title="Could not load analytics"
          description={overviewQuery.error?.message}
          onRetry={() => overviewQuery.refetch()}
        />
      </PageContainer>
    )
  }

  const ov = overviewQuery.data

  return (
    <PageContainer>
      <PageHeader
        title="Analytics"
        subtitle="Database-backed pipeline velocity, AI confidence, and conversion effectiveness."
        actions={<DateRangePicker value={dateRange} onChange={setDateRange} />}
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="Lead-to-Meeting"
          value={`${ov.lead_to_meeting_rate}%`}
          change={`${ov.total_leads} total`}
          trend="up"
          icon={CalendarCheck}
          accentColor="violet"
        />
        <MetricCard
          title="Meeting-to-Customer"
          value={`${ov.meeting_to_customer_rate}%`}
          change={`${ov.converted_leads} converted`}
          trend="up"
          icon={TrendingUp}
          accentColor="success"
        />
        <MetricCard
          title="Conversion Rate"
          value={`${ov.conversion_rate}%`}
          change="Live SQL"
          trend="up"
          icon={Clock}
          accentColor="info"
        />
        <MetricCard
          title="Mean AI Confidence"
          value={`${ov.mean_confidence}%`}
          change="Validated"
          trend="up"
          icon={Sparkles}
          accentColor="warning"
        />
      </section>

      <section className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <ChartContainer
          title="Lead Acquisition Over Time"
          subtitle="Inbound enquiries across Instagram & Website"
          className="lg:col-span-8"
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={trendQuery.data ?? []} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
              <defs>
                <linearGradient id="totalGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#7167F8" stopOpacity={0.28} />
                  <stop offset="95%" stopColor="#7167F8" stopOpacity={0} />
                </linearGradient>
              </defs>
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
              <Area type="monotone" dataKey="total" name="Total Leads" stroke="#7167F8" strokeWidth={2.5} fill="url(#totalGrad)" />
            </AreaChart>
          </ResponsiveContainer>
        </ChartContainer>

        <ChartContainer
          title="Hot / Warm / Cold Split"
          subtitle="Current qualification distribution"
          className="lg:col-span-4"
        >
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={distQuery.data ?? []}
                cx="50%"
                cy="46%"
                innerRadius={56}
                outerRadius={84}
                paddingAngle={4}
                dataKey="value"
              >
                {(distQuery.data ?? []).map((d) => (
                  <Cell key={d.name} fill={d.color} />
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
          title="Qualification Confidence Distribution"
          subtitle="AI certainty buckets across persisted leads"
          className="lg:col-span-6"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={confQuery.data ?? []} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
              <XAxis dataKey="range" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--surface-primary)",
                  borderColor: "var(--border-subtle)",
                  borderRadius: 12,
                  fontSize: 12,
                }}
              />
              <Bar dataKey="count" name="Leads" fill="#7167F8" radius={[8, 8, 0, 0]} barSize={34} />
            </BarChart>
          </ResponsiveContainer>
        </ChartContainer>

        <ChartContainer
          title="Follow-up Effectiveness"
          subtitle="Completion & confirmed booking rates by tier (%)"
          className="lg:col-span-6"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={followUpQuery.data ?? []} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
              <XAxis dataKey="category" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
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
              <Bar dataKey="completed_rate" name="Completed %" fill="#A78BFA" radius={[6, 6, 0, 0]} />
              <Bar dataKey="booking_rate" name="Booked %" fill="#16A37A" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartContainer>

        <ChartContainer
          title="Lead Owner Performance"
          subtitle="Conversion rate (%) by team owner"
          className="lg:col-span-12"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={ownerQuery.data ?? []} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--surface-primary)",
                  borderColor: "var(--border-subtle)",
                  borderRadius: 12,
                  fontSize: 12,
                }}
              />
              <Bar dataKey="conversion_rate" name="Conversion Rate %" fill="#7167F8" radius={[8, 8, 0, 0]} barSize={36} />
            </BarChart>
          </ResponsiveContainer>
        </ChartContainer>
      </section>

      <GlassCard variant="solid" className="p-5">
        <h3 className="text-sm font-semibold text-[var(--text-primary)] mb-3">
          Lead Source Effectiveness Breakdown
        </h3>
        <div className="grid gap-4 sm:grid-cols-2">
          {(sourceQuery.data ?? []).map((src) => (
            <div
              key={src.source}
              className="rounded-[14px] border border-[var(--border-subtle)] bg-[var(--surface-subtle)]/45 p-4 flex items-center justify-between"
            >
              <div>
                <p className="text-sm font-semibold text-[var(--text-primary)]">{src.source}</p>
                <p className="text-xs text-[var(--text-secondary)]">
                  {src.qualified_leads} qualified of {src.total_leads} total leads
                </p>
              </div>
              <div className="text-right">
                <p className="text-lg font-semibold text-[#16A37A]">{src.conversion_rate}%</p>
                <p className="text-[11px] text-[var(--text-muted)]">Avg score {src.avg_score}/100</p>
              </div>
            </div>
          ))}
        </div>
      </GlassCard>
    </PageContainer>
  )
}
