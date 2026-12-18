import { Handle, Position, type NodeProps } from "@xyflow/react"
import { Activity, Cpu, Flame, GitBranch, Inbox, ShieldAlert, Snowflake, Sparkles, Sun } from "lucide-react"
import { cn } from "@/lib/utils"

export interface WorkflowNodeData extends Record<string, unknown> {
  nodeId: string
  title: string
  subtitle: string
  stage: "ingest" | "process" | "ai" | "route" | "outcome"
  status: "healthy" | "active" | "attention"
  metric?: string
}

const stageIcons: Record<WorkflowNodeData["stage"], typeof Activity> = {
  ingest: Inbox,
  process: Cpu,
  ai: Sparkles,
  route: GitBranch,
  outcome: Activity,
}

export function WorkflowNode({ data, selected }: NodeProps) {
  const nodeData = data as WorkflowNodeData
  let Icon = stageIcons[nodeData.stage] ?? Activity
  if (nodeData.nodeId === "node-hot") Icon = Flame
  if (nodeData.nodeId === "node-warm") Icon = Sun
  if (nodeData.nodeId === "node-cold") Icon = Snowflake
  if (nodeData.nodeId === "node-approval") Icon = ShieldAlert

  const statusDot =
    nodeData.status === "healthy"
      ? "bg-[#16A37A]"
      : nodeData.status === "active"
        ? "bg-[#7167F8]"
        : "bg-[#E9A23B]"

  return (
    <div
      className={cn(
        "min-w-[205px] rounded-[15px] border bg-[var(--surface-primary)]/95 px-3.5 py-3 shadow-[0_6px_22px_rgba(15,23,42,0.07)] backdrop-blur-md transition-all cursor-pointer",
        selected
          ? "border-[#7167F8] ring-2 ring-[#7167F8]/25"
          : "border-[var(--border-subtle)] hover:border-[#7167F8]/50"
      )}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!h-2.5 !w-2.5 !border-2 !border-[var(--surface-primary)] !bg-[#7167F8]"
      />
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] bg-[#7167F8]/12 text-[#7167F8]">
            <Icon className="h-4 w-4" />
          </div>
          <div>
            <p className="text-xs font-semibold text-[var(--text-primary)]">{nodeData.title}</p>
            <p className="text-[10px] text-[var(--text-secondary)]">{nodeData.subtitle}</p>
          </div>
        </div>
        <span className={cn("mt-1 h-2 w-2 shrink-0 rounded-full", statusDot)} />
      </div>
      {nodeData.metric && (
        <div className="mt-2 border-t border-[var(--border-subtle)] pt-1.5 text-[10px] font-medium text-[var(--text-muted)]">
          {nodeData.metric}
        </div>
      )}
      <Handle
        type="source"
        position={Position.Right}
        className="!h-2.5 !w-2.5 !border-2 !border-[var(--surface-primary)] !bg-[#7167F8]"
      />
    </div>
  )
}
