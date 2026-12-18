import { useEffect, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  Bot,
  Building2,
  Calendar,
  FileText,
  Gauge,
  Link2,
  MailCheck,
  Save,
  Shield,
  Unplug,
} from "lucide-react"
import { toast } from "sonner"
import { PageContainer } from "@/components/layout/PageContainer"
import { PageHeader } from "@/components/layout/PageHeader"
import { GlassCard } from "@/components/common/GlassCard"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { Switch } from "@/components/ui/switch"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { settingsApi } from "@/services/api/settings.api"
import { googleCalendarApi } from "@/services/api/scheduling.api"
import type { AppSettings, SchedulingSettings } from "@/types"
import { cn } from "@/lib/utils"

const DEFAULT_SCHEDULING_UI: SchedulingSettings = {
  workspaceTimezone: null,
  selectedCalendarId: null,
  selectedCalendarName: null,
  defaultDurationMinutes: null,
  minDurationMinutes: 15,
  maxDurationMinutes: 120,
  bufferBeforeMinutes: 10,
  bufferAfterMinutes: 10,
  minAdvanceNoticeMinutes: 60,
  maxAdvanceBookingDays: 30,
  workingDays: ["monday", "tuesday", "wednesday", "thursday", "friday"],
  workingHoursStart: "09:00",
  workingHoursEnd: "18:00",
  allowWeekendBooking: false,
  maxSlotsToDisplay: 6,
  autoSendClarification: false,
  approvalExpiryHours: 24,
  internalTeamAttendees: [],
}

const WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

type SettingsSection =
  | "general"
  | "ai"
  | "scoring"
  | "policies"
  | "templates"
  | "integrations"
  | "privacy"

const navItems: Array<{ key: SettingsSection; label: string; icon: typeof Building2 }> = [
  { key: "general", label: "General", icon: Building2 },
  { key: "ai", label: "AI Configuration", icon: Bot },
  { key: "scoring", label: "Lead Scoring", icon: Gauge },
  { key: "policies", label: "Follow-up Policies", icon: MailCheck },
  { key: "templates", label: "Message Templates", icon: FileText },
  { key: "integrations", label: "Integrations & Calendar", icon: Link2 },
  { key: "privacy", label: "Privacy & Safety", icon: Shield },
]

export function SettingsPage() {
  const queryClient = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const [active, setActive] = useState<SettingsSection>(
    (searchParams.get("tab") as SettingsSection) || "general"
  )
  const [draft, setDraft] = useState<AppSettings | null>(null)

  const settingsQuery = useQuery({
    queryKey: ["settings"],
    queryFn: settingsApi.get,
  })

  const gcalStatusQuery = useQuery({
    queryKey: ["google-calendar", "status"],
    queryFn: googleCalendarApi.getStatus,
  })

  const calendarsQuery = useQuery({
    queryKey: ["google-calendar", "calendars"],
    queryFn: googleCalendarApi.listCalendars,
    enabled: Boolean(gcalStatusQuery.data?.connected),
  })

  useEffect(() => {
    if (searchParams.get("google_calendar") === "connected") {
      setActive("integrations")
      toast.success("Google Calendar connected successfully")
      queryClient.invalidateQueries({ queryKey: ["google-calendar"] })
      searchParams.delete("google_calendar")
      setSearchParams(searchParams, { replace: true })
    }
  }, [searchParams, setSearchParams, queryClient])

  useEffect(() => {
    if (settingsQuery.data) {
      setDraft({
        ...settingsQuery.data,
        scheduling: {
          ...DEFAULT_SCHEDULING_UI,
          ...(settingsQuery.data.scheduling ?? {}),
        },
      })
    }
  }, [settingsQuery.data])

  const connectGcalMutation = useMutation({
    mutationFn: googleCalendarApi.connect,
    onSuccess: (res) => {
      window.location.href = res.authorization_url
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to start Google OAuth"),
  })

  const disconnectGcalMutation = useMutation({
    mutationFn: googleCalendarApi.disconnect,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["google-calendar"] })
      queryClient.invalidateQueries({ queryKey: ["settings"] })
      toast.success("Google Calendar disconnected")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Disconnect failed"),
  })

  const selectCalMutation = useMutation({
    mutationFn: ({ id, name }: { id: string; name?: string }) =>
      googleCalendarApi.selectCalendar(id, name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["google-calendar"] })
      toast.success("Selected Google Calendar updated")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Calendar selection failed"),
  })

  const saveMutation = useMutation({
    mutationFn: (patch: Partial<AppSettings>) => settingsApi.update(patch),
    onSuccess: (updated) => {
      setDraft(updated)
      queryClient.setQueryData(["settings"], updated)
      toast.success("Settings persisted to workspace database")
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to save settings"),
  })

  if (settingsQuery.isLoading || !draft) {
    return (
      <PageContainer>
        <LoadingState rows={5} />
      </PageContainer>
    )
  }

  if (settingsQuery.isError) {
    return (
      <PageContainer>
        <ErrorState
          title="Could not load settings"
          description={settingsQuery.error.message}
          onRetry={() => settingsQuery.refetch()}
        />
      </PageContainer>
    )
  }

  return (
    <PageContainer>
      <PageHeader
        title="Settings"
        subtitle="Configure workspace policies, LangGraph confidence thresholds, scoring weights, and integration readiness."
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <aside className="lg:col-span-3">
          <GlassCard variant="glass" className="p-2.5 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon
              const isActive = active === item.key
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setActive(item.key)}
                  className={cn(
                    "flex w-full items-center gap-2.5 rounded-[11px] px-3 py-2.5 text-xs font-medium transition-colors cursor-pointer",
                    isActive
                      ? "bg-[#7167F8]/14 text-[#7167F8] dark:text-[#B4ACFF]"
                      : "text-[var(--text-secondary)] hover:bg-[var(--surface-subtle)] hover:text-[var(--text-primary)]"
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </button>
              )
            })}
          </GlassCard>
        </aside>

        <div className="lg:col-span-9">
          <GlassCard variant="solid" className="p-6 space-y-6">
            {active === "general" && (
              <>
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    General Workspace Information
                  </h2>
                  <p className="text-xs text-[var(--text-secondary)]">
                    Brand identity and regional formatting preferences
                  </p>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Company Name
                    </label>
                    <Input
                      value={draft.general.companyName}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          general: { ...draft.general, companyName: e.target.value },
                        })
                      }
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Business Email
                    </label>
                    <Input
                      value={draft.general.businessEmail}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          general: { ...draft.general, businessEmail: e.target.value },
                        })
                      }
                    />
                  </div>
                  <div className="space-y-1.5 sm:col-span-2">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Tagline
                    </label>
                    <Input
                      value={draft.general.tagline}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          general: { ...draft.general, tagline: e.target.value },
                        })
                      }
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Time Zone
                    </label>
                    <Select
                      value={draft.general.timezone}
                      onValueChange={(v) =>
                        setDraft({ ...draft, general: { ...draft.general, timezone: v } })
                      }
                    >
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="America/Los_Angeles (PST)">America/Los_Angeles (PST)</SelectItem>
                        <SelectItem value="America/New_York (EST)">America/New_York (EST)</SelectItem>
                        <SelectItem value="Europe/London (GMT)">Europe/London (GMT)</SelectItem>
                        <SelectItem value="Asia/Kolkata (IST)">Asia/Kolkata (IST)</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Date Format
                    </label>
                    <Select
                      value={draft.general.dateFormat}
                      onValueChange={(v) =>
                        setDraft({
                          ...draft,
                          general: {
                            ...draft.general,
                            dateFormat: v as AppSettings["general"]["dateFormat"],
                          },
                        })
                      }
                    >
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="MMM dd, yyyy">MMM dd, yyyy</SelectItem>
                        <SelectItem value="dd/MM/yyyy">dd/MM/yyyy</SelectItem>
                        <SelectItem value="yyyy-MM-dd">yyyy-MM-dd</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                <Button onClick={() => saveMutation.mutate({ general: draft.general })}>
                  <Save className="h-4 w-4" /> Save General Settings
                </Button>
              </>
            )}

            {active === "ai" && (
              <>
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    AI Configuration & Guardrails
                  </h2>
                  <p className="text-xs text-[var(--text-secondary)]">
                    LangGraph qualification thresholds and human review enforcement
                  </p>
                </div>

                <div className="space-y-4">
                  <div className="flex items-center justify-between rounded-[14px] border border-[var(--border-subtle)] p-4">
                    <div>
                      <p className="text-sm font-medium text-[var(--text-primary)]">
                        Enable AI Qualification
                      </p>
                      <p className="text-xs text-[var(--text-secondary)]">
                        Run LangGraph extraction and deterministic scoring on new leads
                      </p>
                    </div>
                    <Switch
                      checked={draft.ai.qualificationEnabled}
                      onCheckedChange={(checked) =>
                        setDraft({ ...draft, ai: { ...draft.ai, qualificationEnabled: checked } })
                      }
                    />
                  </div>

                  <div className="flex items-center justify-between rounded-[14px] border border-[var(--border-subtle)] p-4">
                    <div>
                      <p className="text-sm font-medium text-[var(--text-primary)]">
                        Auto-Generate Draft Replies
                      </p>
                      <p className="text-xs text-[var(--text-secondary)]">
                        Prepare draft messages in Conversations Inbox (requires human send)
                      </p>
                    </div>
                    <Switch
                      checked={draft.ai.autoDraftResponses}
                      onCheckedChange={(checked) =>
                        setDraft({ ...draft, ai: { ...draft.ai, autoDraftResponses: checked } })
                      }
                    />
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-[var(--text-secondary)]">
                        Confidence Threshold ({draft.ai.confidenceThreshold}%)
                      </label>
                      <Input
                        type="number"
                        min={40}
                        max={95}
                        value={draft.ai.confidenceThreshold}
                        onChange={(e) =>
                          setDraft({
                            ...draft,
                            ai: { ...draft.ai, confidenceThreshold: Number(e.target.value) || 75 },
                          })
                        }
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-[var(--text-secondary)]">
                        Server AI Provider
                      </label>
                      <Input
                        value={`${draft.integrations?.ai_provider?.provider ?? "openai"} (${
                          draft.integrations?.ai_provider?.configured
                            ? "API key configured"
                            : "API key not configured — fallback active"
                        })`}
                        disabled
                      />
                    </div>
                  </div>
                </div>
                <Button onClick={() => saveMutation.mutate({ ai: draft.ai })}>
                  <Save className="h-4 w-4" /> Save AI Configuration
                </Button>
              </>
            )}

            {active === "scoring" && (
              <>
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    Lead Scoring Weights
                  </h2>
                  <p className="text-xs text-[var(--text-secondary)]">
                    Used directly by the backend deterministic scoring engine
                  </p>
                </div>

                <div className="space-y-4">
                  {(
                    [
                      ["budgetWeight", "Budget Importance"],
                      ["urgencyWeight", "Urgency Importance"],
                      ["buyingIntentWeight", "Buying Intent Clarity"],
                      ["decisionMakerWeight", "Decision-Maker Availability"],
                      ["businessFitWeight", "Business & Service Fit"],
                    ] as const
                  ).map(([field, label]) => (
                    <div key={field} className="space-y-1.5">
                      <div className="flex justify-between text-xs">
                        <span className="font-medium text-[var(--text-primary)]">{label}</span>
                        <span className="font-semibold text-[#7167F8]">
                          {draft.scoring[field]} pts
                        </span>
                      </div>
                      <input
                        type="range"
                        min={5}
                        max={45}
                        value={draft.scoring[field]}
                        onChange={(e) =>
                          setDraft({
                            ...draft,
                            scoring: { ...draft.scoring, [field]: Number(e.target.value) },
                          })
                        }
                        className="w-full accent-[#7167F8] cursor-pointer"
                      />
                    </div>
                  ))}
                </div>
                <Button onClick={() => saveMutation.mutate({ scoring: draft.scoring })}>
                  <Save className="h-4 w-4" /> Save Scoring Weights
                </Button>
              </>
            )}

            {active === "policies" && (
              <>
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    Follow-up Policies
                  </h2>
                </div>
                <div className="space-y-4">
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Hot Lead Policy
                    </label>
                    <Textarea
                      value={draft.followUpPolicies.hotLeadPolicy}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          followUpPolicies: {
                            ...draft.followUpPolicies,
                            hotLeadPolicy: e.target.value,
                          },
                        })
                      }
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Warm Lead Policy
                    </label>
                    <Textarea
                      value={draft.followUpPolicies.warmLeadPolicy}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          followUpPolicies: {
                            ...draft.followUpPolicies,
                            warmLeadPolicy: e.target.value,
                          },
                        })
                      }
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Cold Lead Nurture Policy
                    </label>
                    <Textarea
                      value={draft.followUpPolicies.coldLeadPolicy}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          followUpPolicies: {
                            ...draft.followUpPolicies,
                            coldLeadPolicy: e.target.value,
                          },
                        })
                      }
                    />
                  </div>
                </div>
                <Button
                  onClick={() =>
                    saveMutation.mutate({ followUpPolicies: draft.followUpPolicies })
                  }
                >
                  <Save className="h-4 w-4" /> Save Policies
                </Button>
              </>
            )}

            {active === "templates" && (
              <>
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    Message Templates
                  </h2>
                </div>
                <div className="space-y-4">
                  {(
                    [
                      ["welcome", "Welcome Message"],
                      ["hotResponse", "Hot Lead Response"],
                      ["warmResponse", "Warm Lead Response"],
                      ["coldNurture", "Cold Lead Nurture"],
                      ["meetingInvite", "Meeting Invitation"],
                    ] as const
                  ).map(([key, label]) => (
                    <div key={key} className="space-y-1.5">
                      <label className="text-xs font-medium text-[var(--text-secondary)]">
                        {label}
                      </label>
                      <Textarea
                        value={draft.templates[key]}
                        onChange={(e) =>
                          setDraft({
                            ...draft,
                            templates: { ...draft.templates, [key]: e.target.value },
                          })
                        }
                      />
                    </div>
                  ))}
                </div>
                <Button onClick={() => saveMutation.mutate({ templates: draft.templates })}>
                  <Save className="h-4 w-4" /> Save Templates
                </Button>
              </>
            )}

            {active === "integrations" && (
              <div className="space-y-6">
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    Google Calendar OAuth & External Integrations
                  </h2>
                  <p className="text-xs text-[var(--text-secondary)]">
                    Connect your workspace Google Calendar via OAuth 2.0 and configure deterministic scheduling rules.
                  </p>
                </div>

                {/* Google Calendar OAuth Card */}
                <div className="rounded-[16px] border border-[#7167F8]/25 bg-[#7167F8]/5 p-4 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5">
                      <Calendar className="h-5 w-5 text-[#7167F8]" />
                      <div>
                        <p className="text-sm font-semibold text-[var(--text-primary)]">
                          Google Calendar
                        </p>
                        <p className="text-xs text-[var(--text-secondary)]">
                          {gcalStatusQuery.data?.connected
                            ? `Connected (${gcalStatusQuery.data.connected_email ?? "Google Account"})`
                            : gcalStatusQuery.data?.requires_reauth
                              ? "Token expired or revoked — reconnect required"
                              : gcalStatusQuery.data?.oauth_configured
                                ? "Ready to connect via Google OAuth"
                                : "Set GOOGLE_CLIENT_ID & GOOGLE_CLIENT_SECRET in backend/.env"}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge
                        variant={
                          gcalStatusQuery.data?.connected
                            ? "success"
                            : gcalStatusQuery.data?.requires_reauth
                              ? "warning"
                              : "secondary"
                        }
                      >
                        {gcalStatusQuery.data?.connection_status ?? "unconfigured"}
                      </Badge>
                      {gcalStatusQuery.data?.connected ? (
                        <Button
                          variant="destructive"
                          size="sm"
                          onClick={() => disconnectGcalMutation.mutate()}
                          disabled={disconnectGcalMutation.isPending}
                        >
                          <Unplug className="h-3.5 w-3.5" />
                          Disconnect
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          onClick={() => connectGcalMutation.mutate()}
                          disabled={
                            !gcalStatusQuery.data?.oauth_configured ||
                            connectGcalMutation.isPending
                          }
                        >
                          <Calendar className="h-3.5 w-3.5" />
                          Connect Google Calendar
                        </Button>
                      )}
                    </div>
                  </div>

                  {gcalStatusQuery.data?.last_error && (
                    <p className="text-xs text-[#E45B65]">{gcalStatusQuery.data.last_error}</p>
                  )}

                  {gcalStatusQuery.data?.connected && (
                    <div className="space-y-1.5 border-t border-[var(--border-subtle)] pt-3">
                      <label className="text-xs font-medium text-[var(--text-secondary)]">
                        Selected Calendar for Availability & Bookings
                      </label>
                      <Select
                        value={
                          draft.scheduling?.selectedCalendarId ??
                          gcalStatusQuery.data.selected_calendar_id ??
                          "primary"
                        }
                        onValueChange={(calId) => {
                          const found = calendarsQuery.data?.find((c) => c.id === calId)
                          setDraft({
                            ...draft,
                            scheduling: {
                              ...(draft.scheduling ?? DEFAULT_SCHEDULING_UI),
                              selectedCalendarId: calId,
                              selectedCalendarName: found?.summary ?? calId,
                            },
                          })
                          selectCalMutation.mutate({ id: calId, name: found?.summary })
                        }}
                      >
                        <SelectTrigger>
                          <SelectValue placeholder="Choose a calendar" />
                        </SelectTrigger>
                        <SelectContent>
                          {(calendarsQuery.data ?? []).map((cal) => (
                            <SelectItem key={cal.id} value={cal.id}>
                              {cal.summary} ({cal.time_zone}){cal.primary ? " · Primary" : ""}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                  )}
                </div>

                {/* Other Integration Statuses */}
                <div className="grid gap-3 sm:grid-cols-2">
                  {(["email", "instagram", "website", "microsoft_teams"] as const).map(
                    (key) => {
                      const info = draft.integrations?.[key]
                      return (
                        <div
                          key={key}
                          className="rounded-[14px] border border-[var(--border-subtle)] p-4 space-y-2"
                        >
                          <p className="text-sm font-medium text-[var(--text-primary)]">
                            {info?.label ?? key}
                          </p>
                          <Badge variant={info?.configured ? "success" : "secondary"}>
                            {info?.configured ? "Configured" : "Not Configured"}
                          </Badge>
                        </div>
                      )
                    }
                  )}
                </div>

                {/* Workspace Scheduling Rules */}
                {draft.scheduling && (
                  <div className="space-y-4 border-t border-[var(--border-subtle)] pt-5">
                    <div>
                      <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                        Appointment Scheduling Rules
                      </h3>
                      <p className="text-xs text-[var(--text-secondary)]">
                        Enforced deterministically when computing slots from Google Calendar FreeBusy.
                      </p>
                    </div>

                    <div className="grid gap-4 sm:grid-cols-2">
                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Workspace Timezone (IANA)
                        </label>
                        <Input
                          placeholder="e.g. Asia/Kolkata or America/New_York"
                          value={draft.scheduling.workspaceTimezone ?? ""}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                workspaceTimezone: e.target.value || null,
                              },
                            })
                          }
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Default Duration (minutes, optional)
                        </label>
                        <Input
                          type="number"
                          min={10}
                          max={240}
                          placeholder="Leave blank to ask customer"
                          value={draft.scheduling.defaultDurationMinutes ?? ""}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                defaultDurationMinutes: e.target.value
                                  ? Number(e.target.value)
                                  : null,
                              },
                            })
                          }
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Working Hours Start (HH:MM)
                        </label>
                        <Input
                          value={draft.scheduling.workingHoursStart}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                workingHoursStart: e.target.value,
                              },
                            })
                          }
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Working Hours End (HH:MM)
                        </label>
                        <Input
                          value={draft.scheduling.workingHoursEnd}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                workingHoursEnd: e.target.value,
                              },
                            })
                          }
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Buffer Before Meeting (min)
                        </label>
                        <Input
                          type="number"
                          min={0}
                          max={120}
                          value={draft.scheduling.bufferBeforeMinutes}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                bufferBeforeMinutes: Number(e.target.value),
                              },
                            })
                          }
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Buffer After Meeting (min)
                        </label>
                        <Input
                          type="number"
                          min={0}
                          max={120}
                          value={draft.scheduling.bufferAfterMinutes}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                bufferAfterMinutes: Number(e.target.value),
                              },
                            })
                          }
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Min Advance Notice (min)
                        </label>
                        <Input
                          type="number"
                          min={0}
                          value={draft.scheduling.minAdvanceNoticeMinutes}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                minAdvanceNoticeMinutes: Number(e.target.value),
                              },
                            })
                          }
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Max Advance Window (days)
                        </label>
                        <Input
                          type="number"
                          min={1}
                          max={365}
                          value={draft.scheduling.maxAdvanceBookingDays}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                maxAdvanceBookingDays: Number(e.target.value),
                              },
                            })
                          }
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="text-xs font-medium text-[var(--text-secondary)]">
                          Max Slots to Display
                        </label>
                        <Input
                          type="number"
                          min={1}
                          max={24}
                          value={draft.scheduling.maxSlotsToDisplay}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                maxSlotsToDisplay: Number(e.target.value),
                              },
                            })
                          }
                        />
                      </div>

                      <div className="flex items-center justify-between rounded-[12px] border border-[var(--border-subtle)] px-3.5 py-2.5">
                        <span className="text-xs font-medium text-[var(--text-primary)]">
                          Allow Weekend Bookings
                        </span>
                        <Switch
                          checked={draft.scheduling.allowWeekendBooking}
                          onCheckedChange={(checked) =>
                            setDraft({
                              ...draft,
                              scheduling: {
                                ...draft.scheduling!,
                                allowWeekendBooking: checked,
                              },
                            })
                          }
                        />
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-medium text-[var(--text-secondary)]">
                        Working Days
                      </label>
                      <div className="flex flex-wrap gap-1.5">
                        {WEEKDAYS.map((day) => {
                          const enabled = draft.scheduling!.workingDays.includes(day)
                          return (
                            <button
                              key={day}
                              type="button"
                              onClick={() => {
                                const current = draft.scheduling!.workingDays
                                const next = enabled
                                  ? current.filter((d) => d !== day)
                                  : [...current, day]
                                setDraft({
                                  ...draft,
                                  scheduling: { ...draft.scheduling!, workingDays: next },
                                })
                              }}
                              className={cn(
                                "rounded-full px-3 py-1 text-xs font-medium capitalize transition-colors cursor-pointer",
                                enabled
                                  ? "bg-[#7167F8] text-white"
                                  : "bg-[var(--surface-subtle)] text-[var(--text-secondary)]"
                              )}
                            >
                              {day.slice(0, 3)}
                            </button>
                          )
                        })}
                      </div>
                    </div>

                    <Button
                      onClick={() => saveMutation.mutate({ scheduling: draft.scheduling })}
                      disabled={saveMutation.isPending}
                    >
                      <Save className="h-4 w-4" />
                      Save Scheduling Rules
                    </Button>
                  </div>
                )}
              </div>
            )}

            {active === "privacy" && (
              <>
                <div>
                  <h2 className="text-base font-semibold text-[var(--text-primary)]">
                    Privacy & Safety Controls
                  </h2>
                </div>

                <div className="space-y-4">
                  <div className="flex items-center justify-between rounded-[14px] border border-[var(--border-subtle)] p-4">
                    <div>
                      <p className="text-sm font-medium text-[var(--text-primary)]">
                        Mask PII in Diagnostic Views
                      </p>
                    </div>
                    <Switch
                      checked={draft.privacy.maskPiiInDiagnostics}
                      onCheckedChange={(checked) =>
                        setDraft({
                          ...draft,
                          privacy: { ...draft.privacy, maskPiiInDiagnostics: checked },
                        })
                      }
                    />
                  </div>

                  <div className="flex items-center justify-between rounded-[14px] border border-[var(--border-subtle)] p-4">
                    <div>
                      <p className="text-sm font-medium text-[var(--text-primary)]">
                        Enforce Opt-Out Restrictions
                      </p>
                    </div>
                    <Switch
                      checked={draft.privacy.optOutRespectEnabled}
                      onCheckedChange={(checked) =>
                        setDraft({
                          ...draft,
                          privacy: { ...draft.privacy, optOutRespectEnabled: checked },
                        })
                      }
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Sensitive Escalation Keywords
                    </label>
                    <Input
                      value={draft.privacy.sensitiveKeywords}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          privacy: { ...draft.privacy, sensitiveKeywords: e.target.value },
                        })
                      }
                    />
                  </div>
                </div>
                <Button onClick={() => saveMutation.mutate({ privacy: draft.privacy })}>
                  <Save className="h-4 w-4" /> Save Privacy Settings
                </Button>
              </>
            )}
          </GlassCard>
        </div>
      </div>
    </PageContainer>
  )
}
