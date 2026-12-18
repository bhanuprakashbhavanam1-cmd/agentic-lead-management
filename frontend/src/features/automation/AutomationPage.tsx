import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { format } from "date-fns"
import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import { Activity, CheckCircle2, Clock, RefreshCw, XCircle } from "lucide-react"
import { PageContainer } from "@/components/layout/PageContainer"
import { PageHeader } from "@/components/layout/PageHeader"
import { GlassCard } from "@/components/common/GlassCard"
import { MetricCard } from "@/components/common/MetricCard"
import { SlideOverPanel } from "@/components/common/SlideOverPanel"
import { StatusBadge } from "@/components/common/StatusBadge"
import { SourceBadge } from "@/components/common/SourceBadge"
import { WorkflowNode } from "@/components/automation/WorkflowNode"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { EmptyState } from "@/components/feedback/EmptyState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { automationApi } from "@/services/api/automation.api"
import type { WorkflowNodeTelemetry } from "@/types"

const nodeTypes = { workflowNode: WorkflowNode }

const nodePositions: Record<string, { x: number; y: number }> = {
  "node-source": { x: 20, y: 170 },
  "node-capture": { x: 265, y: 170 },
  "node-normalize": { x: 510, y: 170 },
  "node-extract": { x: 755, y: 170 },
  "node-qualify": { x: 265, y: 330 },
  "node-score": { x: 510, y: 330 },
  "node-route": { x: 755, y: 330 },
  "node-hot": { x: 1030, y: 40 },
  "node-warm": { x: 1030, y: 170 },
  "node-cold": { x: 1030, y: 300 },
  "node-approval": { x: 1030, y: 430 },
}

const edgeStyle = { stroke: "#7167F8", strokeWidth: 1.8 }
const markerEnd = { type: MarkerType.ArrowClosed, color: "#7167F8" }

const initialEdges: Edge[] = [
  { id: "e1", source: "node-source", target: "node-capture", animated: true, style: edgeStyle, markerEnd },
  { id: "e2", source: "node-capture", target: "node-normalize", animated: true, style: edgeStyle, markerEnd },
  { id: "e3", source: "node-normalize", target: "node-extract", animated: true, style: edgeStyle, markerEnd },
  { id: "e4", source: "node-extract", target: "node-qualify", style: edgeStyle, markerEnd },
  { id: "e5", source: "node-qualify", target: "node-score", animated: true, style: edgeStyle, markerEnd },
  { id: "e6", source: "node-score", target: "node-route", animated: true, style: edgeStyle, markerEnd },
  { id: "e7", source: "node-route", target: "node-hot", label: "Score ≥ 75", style: { stroke: "#E45B65", strokeWidth: 1.8 }, markerEnd: { type: MarkerType.ArrowClosed, color: "#E45B65" } },
  { id: "e8", source: "node-route", target: "node-warm", label: "52–74", style: { stroke: "#E9A23B", strokeWidth: 1.8 }, markerEnd: { type: MarkerType.ArrowClosed, color: "#E9A23B" } },
  { id: "e9", source: "node-route", target: "node-cold", label: "< 52", style: { stroke: "#5595E8", strokeWidth: 1.8 }, markerEnd: { type: MarkerType.ArrowClosed, color: "#5595E8" } },
  { id: "e10", source: "node-route", target: "node-approval", label: "Oversight Policy", animated: true, style: { stroke: "#7167F8", strokeWidth: 1.8 }, markerEnd },
]

export function AutomationPage() {
  const [selectedNode, setSelectedNode] = useState<WorkflowNodeTelemetry | null>(null)

  const summaryQuery = useQuery({
    queryKey: ["automation", "summary"],
    queryFn: automationApi.summary,
  })
  const nodesQuery = useQuery({
    queryKey: ["automation", "nodes"],
    queryFn: automationApi.nodes,
  })
  const executionsQuery = useQuery({
    queryKey: ["automation", "executions"],
    queryFn: () => automationApi.executions(50),
  })

  const flowNodes: Node[] = useMemo(() => {
    return (nodesQuery.data ?? []).map((n) => ({
      id: n.id,
      type: "workflowNode",
      position: nodePositions[n.id] ?? { x: 0, y: 0 },
      data: {
        nodeId: n.id,
        title: n.title,
        subtitle: n.subtitle,
        stage: n.stage,
        status: n.status,
        metric: `${n.total_count} runs · ${n.avg_duration_ms}ms avg`,
      },
    }))
  }, [nodesQuery.data])

  const summary = summaryQuery.data

  if (summaryQuery.isError) {
    return (
      <PageContainer>
        <ErrorState
          title="Could not load Automation Center"
          description={summaryQuery.error.message}
          onRetry={() => summaryQuery.refetch()}
        />
      </PageContainer>
    )
  }

  return (
    <PageContainer>
      <PageHeader
        title="Automation Center"
        subtitle="Native LangGraph AI qualification & deterministic decision routing monitor."
        badge={<Badge variant="success">{summary?.status ?? "Active"} · Native Pipeline</Badge>}
        actions={
          <Button
            variant="secondary"
            onClick={() => {
              summaryQuery.refetch()
              nodesQuery.refetch()
              executionsQuery.refetch()
            }}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Telemetry
          </Button>
        }
      />

      {summaryQuery.isLoading || !summary ? (
        <LoadingState rows={2} />
      ) : (
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricCard
            title="Total Executions"
            value={summary.total_executions.toLocaleString()}
            change={`${summary.awaiting_review} awaiting review`}
            trend="up"
            comparisonLabel="persisted runs"
            icon={Activity}
            accentColor="violet"
          />
          <MetricCard
            title="Successful Runs"
            value={summary.successful_executions.toLocaleString()}
            change={
              summary.total_executions > 0
                ? `${Math.round((summary.successful_executions / summary.total_executions) * 100)}%`
                : "—"
            }
            trend="up"
            comparisonLabel="completion rate"
            icon={CheckCircle2}
            accentColor="success"
          />
          <MetricCard
            title="Failed Runs"
            value={summary.failed_executions}
            change={summary.failed_executions === 0 ? "Healthy" : "Check errors"}
            trend={summary.failed_executions === 0 ? "up" : "down"}
            comparisonLabel="retry & dead-letter"
            icon={XCircle}
            accentColor="danger"
          />
          <MetricCard
            title="Avg Processing Time"
            value={`${(summary.avg_processing_ms / 1000).toFixed(2)}s`}
            change={`${summary.avg_processing_ms}ms`}
            trend="neutral"
            comparisonLabel="per lead"
            icon={Clock}
            accentColor="info"
          />
        </section>
      )}

      <GlassCard variant="solid" className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-5 py-3.5">
          <div>
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Native Lead Qualification Pipeline
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Click any node to inspect live execution count and stage telemetry
            </p>
          </div>
          <Badge variant="outline">LangGraph Orchestration</Badge>
        </div>
        <div className="h-[530px] w-full bg-[var(--surface-subtle)]/35">
          <ReactFlow
            nodes={flowNodes}
            edges={initialEdges}
            nodeTypes={nodeTypes}
            fitView
            fitViewOptions={{ padding: 0.16 }}
            onNodeClick={(_, node) => {
              const found = (nodesQuery.data ?? []).find((n) => n.id === node.id)
              if (found) setSelectedNode(found)
            }}
          >
            <Background gap={18} size={1} color="var(--border-subtle)" />
            <Controls showInteractive={false} />
          </ReactFlow>
        </div>
      </GlassCard>

      <GlassCard variant="solid" className="p-5">
        <div className="mb-4">
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">
            Pipeline Execution History
          </h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Database-backed workflow execution trace
          </p>
        </div>

        {executionsQuery.isLoading ? (
          <LoadingState rows={4} />
        ) : (executionsQuery.data ?? []).length === 0 ? (
          <EmptyState
            title="No workflow runs recorded yet"
            description="Create a lead or send a webhook to trigger the qualification pipeline."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                  <th className="pb-2.5 font-medium">Customer</th>
                  <th className="pb-2.5 font-medium">Source</th>
                  <th className="pb-2.5 font-medium">Routed Branch</th>
                  <th className="pb-2.5 font-medium">Status</th>
                  <th className="pb-2.5 font-medium">Duration</th>
                  <th className="pb-2.5 font-medium">Summary</th>
                  <th className="pb-2.5 font-medium text-right">Started</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {executionsQuery.data!.map((wf) => (
                  <tr key={wf.id} className="hover:bg-[var(--surface-subtle)]/60">
                    <td className="py-3 pr-3 font-semibold text-[var(--text-primary)]">
                      {wf.customer_name ?? wf.lead_id}
                    </td>
                    <td className="py-3 pr-3">
                      {wf.source ? <SourceBadge source={wf.source} /> : "—"}
                    </td>
                    <td className="py-3 pr-3">
                      <Badge variant="secondary">{wf.routed_branch ?? "Pending"}</Badge>
                    </td>
                    <td className="py-3 pr-3">
                      <StatusBadge status={wf.execution_status} />
                    </td>
                    <td className="py-3 pr-3 tabular-nums text-[var(--text-secondary)]">
                      {wf.duration_ms} ms
                    </td>
                    <td className="max-w-[280px] truncate py-3 pr-3 text-[var(--text-secondary)]">
                      {wf.error_message ?? wf.summary ?? "—"}
                    </td>
                    <td className="whitespace-nowrap py-3 text-right text-[var(--text-muted)]">
                      {format(new Date(wf.started_at), "MMM d, HH:mm")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </GlassCard>

      <SlideOverPanel
        open={Boolean(selectedNode)}
        onClose={() => setSelectedNode(null)}
        title={selectedNode?.title ?? ""}
        subtitle={selectedNode?.subtitle}
      >
        {selectedNode && (
          <div className="space-y-5 text-xs">
            <div className="flex items-center justify-between rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-subtle)]/60 p-3">
              <div>
                <p className="text-[var(--text-muted)]">Stage Status</p>
                <p className="mt-0.5 font-semibold capitalize text-[var(--text-primary)]">
                  {selectedNode.status}
                </p>
              </div>
              <div className="text-right">
                <p className="text-[var(--text-muted)]">Observed Runs / Avg Latency</p>
                <p className="mt-0.5 font-semibold text-[var(--text-primary)]">
                  {selectedNode.total_count} · {selectedNode.avg_duration_ms} ms
                </p>
              </div>
            </div>

            <div>
              <p className="font-semibold text-[var(--text-secondary)]">Node Description</p>
              <p className="mt-1 leading-relaxed text-[var(--text-primary)]">
                {selectedNode.description}
              </p>
              {selectedNode.last_execution && (
                <p className="mt-2 text-[var(--text-muted)]">
                  Last execution: {format(new Date(selectedNode.last_execution), "MMM d, yyyy HH:mm")}
                </p>
              )}
            </div>
          </div>
        )}
      </SlideOverPanel>
    </PageContainer>
  )
}
