import { Badge } from "@/components/ui/badge"
import type { LeadCategory, LeadStatus } from "@/types"
import { Flame, Snowflake, Sun } from "lucide-react"

export function StatusBadge({ status }: { status: LeadStatus | string }) {
  const variantMap: Record<string, "default" | "success" | "warning" | "danger" | "info" | "secondary"> = {
    New: "info",
    "AI Qualified": "default",
    "Pending Approval": "warning",
    "Follow-up Scheduled": "info",
    "Meeting Booked": "default",
    Converted: "success",
    Nurture: "secondary",
    Archived: "secondary",
    Queued: "info",
    Running: "default",
    Completed: "success",
    "Awaiting Human Review": "warning",
    Failed: "danger",
    approved: "success",
    pending: "warning",
    rejected: "danger",
    needs_information: "info",
    cancelled: "secondary",
    Open: "default",
    "AI Draft Ready": "info",
    "Waiting on Customer": "warning",
    Resolved: "success",
  }

  const labelMap: Record<string, string> = {
    approved: "Approved",
    pending: "Pending Review",
    rejected: "Rejected",
    needs_information: "Needs Info",
    cancelled: "Cancelled",
  }

  return <Badge variant={variantMap[status] ?? "secondary"}>{labelMap[status] ?? status}</Badge>
}

export function CategoryBadge({ category }: { category: LeadCategory }) {
  if (category === "hot") {
    return (
      <Badge variant="danger" className="font-semibold">
        <Flame className="h-3 w-3" />
        Hot
      </Badge>
    )
  }
  if (category === "warm") {
    return (
      <Badge variant="warning" className="font-semibold">
        <Sun className="h-3 w-3" />
        Warm
      </Badge>
    )
  }
  return (
    <Badge variant="info" className="font-semibold">
      <Snowflake className="h-3 w-3" />
      Cold
    </Badge>
  )
}
