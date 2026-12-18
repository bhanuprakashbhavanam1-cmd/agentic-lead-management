import { useLocation, Link } from "react-router-dom"
import { HelpCircle, Menu, Moon, Search, Sparkles, Sun } from "lucide-react"
import { useUIStore } from "@/stores/uiStore"
import { NotificationPanel } from "./NotificationPanel"
import { UserProfileMenu } from "./UserProfileMenu"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Badge } from "@/components/ui/badge"

const routeMeta: Array<{ match: (path: string) => boolean; group: string; title: string }> = [
  { match: (p) => p === "/dashboard", group: "Workspace", title: "Executive Dashboard" },
  { match: (p) => p === "/leads", group: "Workspace", title: "Lead Management" },
  { match: (p) => p.startsWith("/leads/"), group: "Leads", title: "Lead Profile" },
  { match: (p) => p === "/conversations", group: "Workspace", title: "Conversations Inbox" },
  { match: (p) => p === "/approvals", group: "Workspace", title: "Approval Center" },
  { match: (p) => p === "/appointments", group: "Workspace", title: "Appointments" },
  { match: (p) => p === "/activity", group: "Intelligence", title: "AI Activity & Audit Logs" },
  { match: (p) => p === "/automation", group: "Intelligence", title: "Automation Center" },
  { match: (p) => p === "/analytics", group: "Intelligence", title: "Analytics" },
  { match: (p) => p === "/team", group: "Management", title: "Team Management" },
  { match: (p) => p === "/audit-logs", group: "Management", title: "Audit Logs" },
  { match: (p) => p === "/settings", group: "Management", title: "Settings" },
]

export function TopNavigation() {
  const location = useLocation()
  const { theme, toggleTheme, setMobileMenuOpen, setCommandSearchOpen } = useUIStore()

  const current =
    routeMeta.find((r) => r.match(location.pathname)) ?? {
      group: "Workspace",
      title: "LeadPilot AI",
    }

  return (
    <header className="sticky top-0 z-30 px-3 pt-3 sm:px-6 lg:px-8">
      <div className="glass-surface-strong flex h-14 items-center justify-between gap-3 rounded-[16px] px-3.5 sm:px-4">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Open navigation"
            className="flex h-9 w-9 items-center justify-center rounded-[10px] border border-[var(--border-subtle)] bg-[var(--surface-primary)]/80 text-[var(--text-primary)] lg:hidden cursor-pointer"
          >
            <Menu className="h-4 w-4" />
          </button>

          <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs sm:text-sm min-w-0">
            <Link
              to="/dashboard"
              className="hidden text-[var(--text-secondary)] hover:text-[var(--text-primary)] sm:inline"
            >
              {current.group}
            </Link>
            <span className="hidden text-[var(--text-muted)] sm:inline">/</span>
            <span className="truncate font-semibold text-[var(--text-primary)]">
              {current.title}
            </span>
            <Badge variant="default" className="hidden md:inline-flex text-[10px] px-2 py-0">
              <Sparkles className="h-2.5 w-2.5" />
              LangGraph Engine
            </Badge>
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setCommandSearchOpen(true)}
            className="flex h-9 items-center gap-2.5 rounded-[11px] border border-[var(--border-subtle)] bg-[var(--surface-primary)]/85 px-3 text-xs text-[var(--text-secondary)] transition-colors hover:border-[#7167F8]/40 hover:text-[var(--text-primary)] sm:w-56 md:w-64 justify-between cursor-pointer"
          >
            <span className="flex items-center gap-2 truncate">
              <Search className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
              <span className="hidden sm:inline truncate">Search leads, threads...</span>
            </span>
            <kbd className="hidden rounded border border-[var(--border-subtle)] bg-[var(--surface-subtle)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--text-muted)] sm:inline-block">
              ⌘K
            </kbd>
          </button>

          <NotificationPanel />

          <Popover>
            <PopoverTrigger asChild>
              <button
                type="button"
                aria-label="Help"
                className="hidden sm:flex h-9 w-9 items-center justify-center rounded-[11px] border border-[var(--border-subtle)] bg-[var(--surface-primary)]/80 text-[var(--text-secondary)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                <HelpCircle className="h-4 w-4" />
              </button>
            </PopoverTrigger>
            <PopoverContent className="w-72 text-xs space-y-2">
              <p className="font-semibold text-[var(--text-primary)]">LeadPilot AI Workspace</p>
              <p className="text-[var(--text-secondary)] leading-relaxed">
                Connected to FastAPI & PostgreSQL. AI qualifications run through LangGraph with
                deterministic scoring and human-in-the-loop approval guardrails.
              </p>
              <p className="text-[11px] text-[#7167F8] font-medium">
                Press ⌘K (or Ctrl+K) anywhere to jump to leads or workspace pages.
              </p>
            </PopoverContent>
          </Popover>

          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="flex h-9 w-9 items-center justify-center rounded-[11px] border border-[var(--border-subtle)] bg-[var(--surface-primary)]/80 text-[var(--text-secondary)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
          </button>

          <UserProfileMenu />
        </div>
      </div>
    </header>
  )
}
