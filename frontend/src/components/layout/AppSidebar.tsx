import { NavLink, useLocation } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import {
  Activity,
  BarChart3,
  Calendar,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  FileSearch,
  GitBranch,
  LayoutDashboard,
  MessageSquare,
  Settings,
  Users,
  UserCog,
  X,
} from "lucide-react"
import { cn, getInitials } from "@/lib/utils"
import { useUIStore } from "@/stores/uiStore"
import { useAuthStore } from "@/stores/authStore"
import { approvalsApi } from "@/services/api/approvals.api"
import { conversationsApi } from "@/services/api/conversations.api"
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"

interface NavItem {
  label: string
  to: string
  icon: typeof LayoutDashboard
  badge?: number
}

interface NavGroup {
  title: string
  items: NavItem[]
}

export function AppSidebar() {
  const location = useLocation()
  const { sidebarCollapsed, toggleSidebar, mobileMenuOpen, setMobileMenuOpen } = useUIStore()
  const user = useAuthStore((s) => s.user)

  const { data: pendingApprovals = [] } = useQuery({
    queryKey: ["approvals", { status: "pending" }],
    queryFn: () => approvalsApi.list({ status: "pending" }),
  })

  const { data: conversations = [] } = useQuery({
    queryKey: ["conversations"],
    queryFn: () => conversationsApi.list(),
  })

  const unreadConvs = conversations.reduce((acc, c) => acc + c.unread_count, 0)

  const navGroups: NavGroup[] = [
    {
      title: "WORKSPACE",
      items: [
        { label: "Overview", to: "/dashboard", icon: LayoutDashboard },
        { label: "Leads", to: "/leads", icon: Users },
        { label: "Conversations", to: "/conversations", icon: MessageSquare, badge: unreadConvs },
        { label: "Approvals", to: "/approvals", icon: CheckSquare, badge: pendingApprovals.length },
        { label: "Appointments", to: "/appointments", icon: Calendar },
      ],
    },
    {
      title: "INTELLIGENCE",
      items: [
        { label: "AI Activity", to: "/activity", icon: Activity },
        { label: "Automation Center", to: "/automation", icon: GitBranch },
        { label: "Analytics", to: "/analytics", icon: BarChart3 },
      ],
    },
    {
      title: "MANAGEMENT",
      items: [
        { label: "Team", to: "/team", icon: UserCog },
        { label: "Audit Logs", to: "/audit-logs", icon: FileSearch },
        { label: "Settings", to: "/settings", icon: Settings },
      ],
    },
  ]

  const displayName = user?.full_name ?? "Workspace User"
  const displayRole = user?.role?.replace("_", " ").toUpperCase() ?? "MEMBER"

  const renderSidebarContent = (isMobile = false) => {
    const collapsed = isMobile ? false : sidebarCollapsed

    return (
      <div className="flex h-full flex-col">
        <div
          className={cn(
            "flex items-center justify-between px-4 py-4 border-b border-[var(--border-subtle)]/70",
            collapsed && "justify-center px-2"
          )}
        >
          <NavLink
            to="/dashboard"
            onClick={() => isMobile && setMobileMenuOpen(false)}
            className="flex items-center gap-3 min-w-0"
          >
            <img src="/logo.svg" alt="LeadPilot AI" className="h-9 w-9 shrink-0 rounded-[11px] shadow-xs" />
            {!collapsed && (
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold tracking-tight text-[var(--text-primary)]">
                  LeadPilot AI
                </p>
                <p className="truncate text-[11px] font-medium text-[var(--text-secondary)]">
                  Intelligent CRM
                </p>
              </div>
            )}
          </NavLink>

          {isMobile ? (
            <button
              type="button"
              onClick={() => setMobileMenuOpen(false)}
              className="rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-[var(--surface-subtle)] cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          ) : (
            <button
              type="button"
              onClick={toggleSidebar}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              className={cn(
                "hidden lg:flex h-7 w-7 items-center justify-center rounded-[8px] border border-[var(--border-subtle)] bg-[var(--surface-primary)]/80 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] cursor-pointer",
                collapsed && "absolute -right-3.5 top-5 z-20 shadow-sm"
              )}
            >
              {collapsed ? <ChevronRight className="h-3.5 w-3.5" /> : <ChevronLeft className="h-3.5 w-3.5" />}
            </button>
          )}
        </div>

        <TooltipProvider delayDuration={150}>
          <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
            {navGroups.map((group) => (
              <div key={group.title} className="space-y-1">
                {!collapsed && (
                  <p className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--text-muted)]">
                    {group.title}
                  </p>
                )}
                {group.items.map((item) => {
                  const Icon = item.icon
                  const isActive =
                    location.pathname === item.to ||
                    (item.to === "/leads" && location.pathname.startsWith("/leads/"))

                  const linkEl = (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      onClick={() => isMobile && setMobileMenuOpen(false)}
                      className={cn(
                        "group flex items-center justify-between rounded-[11px] px-2.5 py-2 text-[13px] font-medium transition-all duration-150",
                        collapsed && "justify-center px-0 py-2.5",
                        isActive
                          ? "bg-[#7167F8]/14 text-[#7167F8] dark:bg-[#7167F8]/22 dark:text-[#B4ACFF] shadow-[inset_0_0_0_1px_rgba(113,103,248,0.16)]"
                          : "text-[var(--text-secondary)] hover:bg-[var(--surface-subtle)]/80 hover:text-[var(--text-primary)]"
                      )}
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <Icon
                          className={cn(
                            "h-4 w-4 shrink-0 transition-colors",
                            isActive
                              ? "text-[#7167F8] dark:text-[#B4ACFF]"
                              : "text-[var(--text-secondary)] group-hover:text-[var(--text-primary)]"
                          )}
                        />
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </div>
                      {!collapsed && item.badge !== undefined && item.badge > 0 && (
                        <span
                          className={cn(
                            "ml-2 flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[10px] font-semibold tabular-nums",
                            isActive
                              ? "bg-[#7167F8] text-white"
                              : "bg-[var(--surface-subtle)] text-[var(--text-secondary)]"
                          )}
                        >
                          {item.badge}
                        </span>
                      )}
                    </NavLink>
                  )

                  if (collapsed) {
                    return (
                      <Tooltip key={item.to}>
                        <TooltipTrigger asChild>{linkEl}</TooltipTrigger>
                        <TooltipContent side="right">
                          <span>{item.label}</span>
                          {item.badge ? ` (${item.badge})` : ""}
                        </TooltipContent>
                      </Tooltip>
                    )
                  }

                  return linkEl
                })}
              </div>
            ))}
          </nav>
        </TooltipProvider>

        <div className="border-t border-[var(--border-subtle)]/70 p-3">
          <div
            className={cn(
              "flex items-center gap-2.5 rounded-[13px] border border-[var(--border-subtle)]/70 bg-[var(--surface-primary)]/75 p-2",
              collapsed && "justify-center p-1.5"
            )}
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] bg-gradient-to-br from-[#7167F8] to-[#A78BFA] text-xs font-semibold text-white">
              {getInitials(displayName)}
            </div>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-semibold text-[var(--text-primary)]">
                  {displayName}
                </p>
                <p className="truncate text-[10px] text-[var(--text-secondary)]">{displayRole}</p>
              </div>
            )}
          </div>
        </div>
      </div>
    )
  }

  return (
    <>
      <aside
        className={cn(
          "relative hidden lg:flex shrink-0 flex-col p-3 pr-0 transition-all duration-200",
          sidebarCollapsed ? "w-[84px]" : "w-[258px]"
        )}
      >
        <div className="glass-surface-strong relative flex h-full flex-col rounded-[20px]">
          {renderSidebarContent(false)}
        </div>
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/35 backdrop-blur-xs"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 flex h-full w-[268px] flex-col border-r border-[var(--border-subtle)] bg-[var(--surface-primary)] shadow-2xl">
            {renderSidebarContent(true)}
          </aside>
        </div>
      )}
    </>
  )
}
