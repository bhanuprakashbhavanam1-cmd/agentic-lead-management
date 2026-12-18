import { Globe, Instagram } from "lucide-react"
import type { LeadSource } from "@/types"
import { cn } from "@/lib/utils"

export function SourceBadge({ source, compact = false }: { source: LeadSource; compact?: boolean }) {
  const isIg = source === "Instagram"
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        isIg
          ? "border-[#E45B65]/20 bg-[#E45B65]/8 text-[#C84258] dark:text-[#F472B6]"
          : "border-[#5595E8]/25 bg-[#5595E8]/10 text-[#3B7BD4] dark:text-[#7CB3F5]"
      )}
    >
      {isIg ? <Instagram className="h-3 w-3" /> : <Globe className="h-3 w-3" />}
      {!compact && <span>{source}</span>}
    </span>
  )
}
