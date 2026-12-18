import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { ArrowRight, MessageSquare, Search, ShieldCheck, Users } from "lucide-react"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { useUIStore } from "@/stores/uiStore"
import { leadsApi } from "@/services/api/leads.api"
import { conversationsApi } from "@/services/api/conversations.api"
import { CategoryBadge } from "@/components/common/StatusBadge"

const quickRoutes = [
  { label: "Executive Dashboard", path: "/dashboard" },
  { label: "Lead Management", path: "/leads" },
  { label: "Conversations Inbox", path: "/conversations" },
  { label: "Approval Center", path: "/approvals" },
  { label: "Automation Center", path: "/automation" },
  { label: "Analytics", path: "/analytics" },
  { label: "AI Activity & Audit Logs", path: "/activity" },
  { label: "Settings", path: "/settings" },
]

export function CommandSearchDialog() {
  const navigate = useNavigate()
  const { commandSearchOpen, setCommandSearchOpen } = useUIStore()
  const [query, setQuery] = useState("")

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault()
        setCommandSearchOpen(!commandSearchOpen)
      }
    }
    window.addEventListener("keydown", onKeyDown)
    return () => window.removeEventListener("keydown", onKeyDown)
  }, [commandSearchOpen, setCommandSearchOpen])

  const { data: leadPage } = useQuery({
    queryKey: ["leads", "command-search", query],
    queryFn: () => leadsApi.list({ search: query || undefined, page: 1, page_size: 6 }),
    enabled: commandSearchOpen,
  })

  const { data: conversations = [] } = useQuery({
    queryKey: ["conversations"],
    queryFn: () => conversationsApi.list(),
    enabled: commandSearchOpen && query.trim().length > 0,
  })

  const filteredConvs = query.trim()
    ? conversations
        .filter(
          (c) =>
            c.customer_name.toLowerCase().includes(query.toLowerCase()) ||
            c.last_message_preview.toLowerCase().includes(query.toLowerCase())
        )
        .slice(0, 4)
    : []

  const goTo = (path: string) => {
    setCommandSearchOpen(false)
    setQuery("")
    navigate(path)
  }

  return (
    <Dialog open={commandSearchOpen} onOpenChange={setCommandSearchOpen}>
      <DialogContent className="max-w-xl p-0 gap-0 overflow-hidden">
        <DialogHeader className="sr-only">
          <DialogTitle>Quick Search</DialogTitle>
        </DialogHeader>
        <div className="flex items-center gap-3 border-b border-[var(--border-subtle)] px-4 py-3">
          <Search className="h-4 w-4 text-[var(--text-muted)]" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search leads, companies, conversations, or pages..."
            className="w-full bg-transparent text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
          />
          <kbd className="rounded border border-[var(--border-subtle)] bg-[var(--surface-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)]">
            ESC
          </kbd>
        </div>

        <div className="max-h-[420px] overflow-y-auto p-3 space-y-4">
          <div>
            <p className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Leads
            </p>
            <div className="space-y-1">
              {(leadPage?.items ?? []).map((lead) => (
                <button
                  key={lead.id}
                  type="button"
                  onClick={() => goTo(`/leads/${lead.id}`)}
                  className="flex w-full items-center justify-between rounded-[11px] px-3 py-2 text-left hover:bg-[var(--surface-subtle)] transition-colors cursor-pointer"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <Users className="h-4 w-4 shrink-0 text-[#7167F8]" />
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-[var(--text-primary)]">
                        {lead.name}{" "}
                        <span className="text-xs font-normal text-[var(--text-secondary)]">
                          · {lead.company ?? lead.lead_code}
                        </span>
                      </p>
                      <p className="truncate text-xs text-[var(--text-muted)]">
                        {lead.requirement}
                      </p>
                    </div>
                  </div>
                  <CategoryBadge category={lead.category} />
                </button>
              ))}
            </div>
          </div>

          {filteredConvs.length > 0 && (
            <div>
              <p className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Conversations
              </p>
              <div className="space-y-1">
                {filteredConvs.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => goTo(`/conversations?id=${c.id}`)}
                    className="flex w-full items-center justify-between rounded-[11px] px-3 py-2 text-left hover:bg-[var(--surface-subtle)] transition-colors cursor-pointer"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <MessageSquare className="h-4 w-4 shrink-0 text-[#5595E8]" />
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-[var(--text-primary)]">
                          {c.customer_name}
                        </p>
                        <p className="truncate text-xs text-[var(--text-muted)]">
                          {c.last_message_preview}
                        </p>
                      </div>
                    </div>
                    <ArrowRight className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                  </button>
                ))}
              </div>
            </div>
          )}

          <div>
            <p className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Navigation
            </p>
            <div className="grid grid-cols-2 gap-1">
              {quickRoutes.map((r) => (
                <button
                  key={r.path}
                  type="button"
                  onClick={() => goTo(r.path)}
                  className="flex items-center gap-2 rounded-[10px] px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--surface-subtle)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  <ShieldCheck className="h-3.5 w-3.5 text-[#7167F8]" />
                  <span>{r.label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  )
}
