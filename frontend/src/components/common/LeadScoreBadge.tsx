import { cn } from "@/lib/utils"

interface LeadScoreBadgeProps {
  score: number
  size?: "sm" | "md"
}

export function LeadScoreBadge({ score, size = "sm" }: LeadScoreBadgeProps) {
  const tone =
    score >= 75
      ? "border-[#16A37A]/25 bg-[#16A37A]/10 text-[#16A37A]"
      : score >= 52
        ? "border-[#E9A23B]/30 bg-[#E9A23B]/12 text-[#B87514] dark:text-[#FBBF24]"
        : "border-[#5595E8]/25 bg-[#5595E8]/10 text-[#3B7BD4] dark:text-[#7CB3F5]"

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-[9px] border font-semibold tabular-nums",
        size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-sm",
        tone
      )}
    >
      <span>{score}</span>
      <span className="text-[10px] font-normal opacity-70">/100</span>
    </span>
  )
}
