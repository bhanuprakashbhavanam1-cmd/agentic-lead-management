import { format } from "date-fns"
import { Bot, Cpu, UserCheck } from "lucide-react"
import type { ActivityActor, ActivityEvent } from "@/types"
import { Badge } from "@/components/ui/badge"

const actorIcon: Record<ActivityActor, typeof Bot> = {
  AI: Bot,
  Human: UserCheck,
  System: Cpu,
}

const actorTone: Record<ActivityActor, string> = {
  AI: "bg-[#7167F8]/12 text-[#7167F8] border-[#7167F8]/25",
  Human: "bg-[#16A37A]/12 text-[#16A37A] border-[#16A37A]/25",
  System: "bg-[#5595E8]/12 text-[#5595E8] border-[#5595E8]/25",
}

export function ActivityTimeline({ events }: { events: ActivityEvent[] }) {
  if (events.length === 0) {
    return (
      <p className="py-6 text-center text-xs text-[var(--text-muted)]">
        No activity events recorded yet.
      </p>
    )
  }

  return (
    <div className="relative space-y-4 pl-5 before:absolute before:left-[11px] before:top-2 before:bottom-2 before:w-px before:bg-[var(--border-subtle)]">
      {events.map((ev) => {
        const Icon = actorIcon[ev.actor] ?? Cpu
        return (
          <div key={ev.id} className="relative flex items-start gap-3">
            <div
              className={`-ml-5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border ${
                actorTone[ev.actor] ?? actorTone.System
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
            </div>
            <div className="min-w-0 flex-1 rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-medium text-[var(--text-primary)]">{ev.event_label}</p>
                <div className="flex items-center gap-2">
                  <Badge variant={ev.actor === "AI" ? "default" : ev.actor === "Human" ? "success" : "info"}>
                    {ev.actor}
                  </Badge>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    {format(new Date(ev.created_at), "MMM d, HH:mm")}
                  </span>
                </div>
              </div>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">{ev.description}</p>
            </div>
          </div>
        )
      })}
    </div>
  )
}
