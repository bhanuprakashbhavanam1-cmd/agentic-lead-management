import type { LucideIcon } from "lucide-react"
import { ArrowDownRight, ArrowUpRight } from "lucide-react"
import { GlassCard } from "./GlassCard"
import { cn } from "@/lib/utils"

interface MetricCardProps {
  title: string
  value: string | number
  change: string
  trend: "up" | "down" | "neutral"
  comparisonLabel?: string
  icon: LucideIcon
  accentColor?: "violet" | "danger" | "warning" | "info" | "success"
  onClick?: () => void
}

const accentStyles: Record<NonNullable<MetricCardProps["accentColor"]>, string> = {
  violet: "bg-[#7167F8]/12 text-[#7167F8]",
  danger: "bg-[#E45B65]/12 text-[#E45B65]",
  warning: "bg-[#E9A23B]/14 text-[#C67E16] dark:text-[#FBBF24]",
  info: "bg-[#5595E8]/12 text-[#5595E8]",
  success: "bg-[#16A37A]/12 text-[#16A37A]",
}

export function MetricCard({
  title,
  value,
  change,
  trend,
  comparisonLabel = "vs last 30d",
  icon: Icon,
  accentColor = "violet",
  onClick,
}: MetricCardProps) {
  return (
    <GlassCard
      variant="glass"
      hoverable
      onClick={onClick}
      className={cn("p-4 sm:p-5", onClick && "cursor-pointer")}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="text-xs font-medium text-[var(--text-secondary)]">{title}</p>
          <p className="text-2xl font-semibold tracking-tight text-[var(--text-primary)] tabular-nums">
            {value}
          </p>
        </div>
        <div className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-[11px]", accentStyles[accentColor])}>
          <Icon className="h-4.5 w-4.5" />
        </div>
      </div>

      <div className="mt-3.5 flex items-center gap-1.5 text-xs">
        <span
          className={cn(
            "inline-flex items-center gap-0.5 rounded-full px-1.5 py-0.5 font-medium",
            trend === "up"
              ? "bg-[#16A37A]/12 text-[#16A37A]"
              : trend === "down"
                ? "bg-[#E45B65]/12 text-[#E45B65]"
                : "bg-[var(--surface-subtle)] text-[var(--text-secondary)]"
          )}
        >
          {trend === "up" && <ArrowUpRight className="h-3 w-3" />}
          {trend === "down" && <ArrowDownRight className="h-3 w-3" />}
          {change}
        </span>
        <span className="text-[var(--text-muted)]">{comparisonLabel}</span>
      </div>
    </GlassCard>
  )
}
