import { cn } from "@/lib/utils"

interface ConfidenceIndicatorProps {
  confidence: number
  showLabel?: boolean
}

export function ConfidenceIndicator({ confidence, showLabel = true }: ConfidenceIndicatorProps) {
  const pct = confidence <= 1 ? Math.round(confidence * 100) : Math.round(confidence)
  const barColor =
    pct >= 85 ? "bg-[#16A37A]" : pct >= 72 ? "bg-[#7167F8]" : "bg-[#E9A23B]"

  return (
    <div className="flex items-center gap-2 min-w-[82px]">
      <div className="h-1.5 w-14 overflow-hidden rounded-full bg-[var(--surface-subtle)]">
        <div
          className={cn("h-full rounded-full transition-all duration-300", barColor)}
          style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
        />
      </div>
      {showLabel && (
        <span className="text-xs font-medium text-[var(--text-secondary)] tabular-nums">
          {pct}%
        </span>
      )}
    </div>
  )
}
