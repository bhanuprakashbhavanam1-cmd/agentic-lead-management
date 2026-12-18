import type { ReactNode } from "react"
import { GlassCard } from "@/components/common/GlassCard"
import { cn } from "@/lib/utils"

interface ChartContainerProps {
  title: string
  subtitle?: string
  action?: ReactNode
  children: ReactNode
  className?: string
  heightClass?: string
}

export function ChartContainer({
  title,
  subtitle,
  action,
  children,
  className,
  heightClass = "h-[270px]",
}: ChartContainerProps) {
  return (
    <GlassCard variant="glass" className={cn("p-5 flex flex-col", className)}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">{title}</h3>
          {subtitle && (
            <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{subtitle}</p>
          )}
        </div>
        {action}
      </div>
      <div className={cn("w-full", heightClass)}>{children}</div>
    </GlassCard>
  )
}
