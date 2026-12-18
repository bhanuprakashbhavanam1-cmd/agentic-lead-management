import { useNavigate } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { formatDistanceToNow } from "date-fns"
import {
  Bell,
  CalendarCheck,
  CheckCheck,
  Mail,
  ShieldAlert,
  Sparkles,
} from "lucide-react"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Button } from "@/components/ui/button"
import { notificationsApi } from "@/services/api/scheduling.api"
import type { AppNotification } from "@/types"
import { cn } from "@/lib/utils"

function notificationIcon(type: string) {
  if (type.includes("email")) return Mail
  if (type.includes("appointment") || type.includes("availability") || type.includes("meet")) {
    return CalendarCheck
  }
  if (type.includes("approval")) return ShieldAlert
  return Sparkles
}

export function NotificationPanel() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const notifQuery = useQuery({
    queryKey: ["notifications"],
    queryFn: () => notificationsApi.list({ limit: 30 }),
    refetchInterval: 20_000,
  })

  const markOneMutation = useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] })
    },
  })

  const markAllMutation = useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] })
    },
  })

  const items = notifQuery.data?.items ?? []
  const unreadCount = notifQuery.data?.unread_count ?? 0

  const handleClickNotification = (item: AppNotification) => {
    if (!item.is_read) {
      markOneMutation.mutate(item.id)
    }
    if (item.related_approval_id && item.notification_type.includes("approval")) {
      navigate("/approvals")
    } else if (item.related_conversation_id) {
      navigate(`/conversations?id=${item.related_conversation_id}`)
    } else if (item.related_appointment_id) {
      navigate("/appointments")
    } else if (item.related_lead_id) {
      navigate(`/leads/${item.related_lead_id}`)
    }
  }

  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-label="Notifications"
          className="relative flex h-9 w-9 items-center justify-center rounded-[11px] border border-[var(--border-subtle)] bg-[var(--surface-primary)]/80 text-[var(--text-secondary)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--text-primary)] cursor-pointer"
        >
          <Bell className="h-4 w-4" />
          {unreadCount > 0 && (
            <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#E45B65] px-1 text-[10px] font-semibold text-white shadow-xs">
              {unreadCount > 99 ? "99+" : unreadCount}
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-[380px] p-0 overflow-hidden">
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-3">
          <div>
            <p className="text-sm font-semibold text-[var(--text-primary)]">Notifications</p>
            <p className="text-[11px] text-[var(--text-muted)]">
              {unreadCount} unread notification{unreadCount === 1 ? "" : "s"}
            </p>
          </div>
          {unreadCount > 0 && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-7 px-2 text-[11px]"
              onClick={() => markAllMutation.mutate()}
              disabled={markAllMutation.isPending}
            >
              <CheckCheck className="h-3.5 w-3.5" />
              Mark all read
            </Button>
          )}
        </div>
        <div className="max-h-96 divide-y divide-[var(--border-subtle)] overflow-y-auto">
          {items.length === 0 ? (
            <p className="px-4 py-8 text-center text-xs text-[var(--text-muted)]">
              No notifications yet.
            </p>
          ) : (
            items.map((item) => {
              const Icon = notificationIcon(item.notification_type)
              const isAlert =
                item.notification_type.includes("failed") ||
                item.notification_type.includes("approval") ||
                item.notification_type.includes("clarification")
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleClickNotification(item)}
                  className={cn(
                    "flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--surface-subtle)]/70 cursor-pointer",
                    !item.is_read && "bg-[#7167F8]/5"
                  )}
                >
                  <div
                    className={cn(
                      "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px]",
                      isAlert
                        ? "bg-[#E9A23B]/15 text-[#C67E16] dark:text-[#FBBF24]"
                        : "bg-[#7167F8]/14 text-[#7167F8]"
                    )}
                  >
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-[var(--text-primary)]">
                        {item.title}
                      </p>
                      {!item.is_read && (
                        <span className="h-2 w-2 shrink-0 rounded-full bg-[#7167F8]" />
                      )}
                    </div>
                    <p className="mt-0.5 line-clamp-2 text-xs text-[var(--text-secondary)]">
                      {item.description}
                    </p>
                    <span className="mt-1 block text-[10px] text-[var(--text-muted)]">
                      {formatDistanceToNow(new Date(item.created_at), { addSuffix: true })}
                    </span>
                  </div>
                </button>
              )
            })
          )}
        </div>
      </PopoverContent>
    </Popover>
  )
}
