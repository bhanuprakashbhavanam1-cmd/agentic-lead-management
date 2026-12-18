import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Mail, Plus, UserPlus } from "lucide-react"
import { toast } from "sonner"
import { PageContainer } from "@/components/layout/PageContainer"
import { PageHeader } from "@/components/layout/PageHeader"
import { GlassCard } from "@/components/common/GlassCard"
import { FilterDropdown } from "@/components/common/FilterDropdown"
import { LoadingState } from "@/components/feedback/LoadingState"
import { ErrorState } from "@/components/feedback/ErrorState"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { teamApi } from "@/services/api/team.api"
import type { UserRole } from "@/types"
import { getInitials } from "@/lib/utils"

const roleOptions: Array<{ label: string; value: UserRole }> = [
  { label: "Admin", value: "admin" },
  { label: "Manager", value: "manager" },
  { label: "Sales Agent", value: "sales_agent" },
]

export function TeamPage() {
  const queryClient = useQueryClient()
  const [inviteOpen, setInviteOpen] = useState(false)
  const [fullName, setFullName] = useState("")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("TempPass123!")
  const [role, setRole] = useState<UserRole>("sales_agent")

  const teamQuery = useQuery({
    queryKey: ["team"],
    queryFn: teamApi.list,
  })

  const inviteMutation = useMutation({
    mutationFn: () => teamApi.invite({ full_name: fullName, email, role, password }),
    onSuccess: (member) => {
      queryClient.invalidateQueries({ queryKey: ["team"] })
      toast.success(`Added ${member.full_name} to workspace`)
      setFullName("")
      setEmail("")
      setInviteOpen(false)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to add member"),
  })

  const roleMutation = useMutation({
    mutationFn: ({ id, nextRole }: { id: string; nextRole: UserRole }) =>
      teamApi.updateRole(id, nextRole),
    onSuccess: (member) => {
      queryClient.invalidateQueries({ queryKey: ["team"] })
      toast.success(`Updated ${member.full_name} role`)
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to update role"),
  })

  if (teamQuery.isLoading) {
    return (
      <PageContainer>
        <LoadingState rows={4} />
      </PageContainer>
    )
  }

  if (teamQuery.isError) {
    return (
      <PageContainer>
        <ErrorState
          title="Could not load team"
          description={teamQuery.error.message}
          onRetry={() => teamQuery.refetch()}
        />
      </PageContainer>
    )
  }

  return (
    <PageContainer>
      <PageHeader
        title="Team Management"
        subtitle="Manage sales owners, approval reviewers, and RBAC permissions."
        actions={
          <Button onClick={() => setInviteOpen(true)}>
            <UserPlus className="h-4 w-4" />
            Add Team Member
          </Button>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {(teamQuery.data ?? []).map((member) => (
          <GlassCard key={member.id} variant="glass" hoverable className="p-5 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-[13px] text-sm font-semibold text-white shadow-xs"
                  style={{ backgroundColor: member.avatar_color }}
                >
                  {getInitials(member.full_name)}
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                    {member.full_name}
                  </h3>
                  <p className="flex items-center gap-1 text-xs text-[var(--text-secondary)]">
                    <Mail className="h-3 w-3" />
                    {member.email}
                  </p>
                </div>
              </div>
              <Badge variant={member.is_active ? "success" : "secondary"}>
                {member.is_active ? "Active" : "Inactive"}
              </Badge>
            </div>

            <div className="grid grid-cols-3 gap-2 rounded-[13px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3 text-center">
              <div>
                <p className="text-[11px] text-[var(--text-muted)]">Assigned</p>
                <p className="text-sm font-semibold text-[var(--text-primary)] tabular-nums">
                  {member.assigned_leads_count}
                </p>
              </div>
              <div>
                <p className="text-[11px] text-[var(--text-muted)]">Approvals</p>
                <p className="text-sm font-semibold text-[var(--text-primary)] tabular-nums">
                  {member.pending_approvals_count}
                </p>
              </div>
              <div>
                <p className="text-[11px] text-[var(--text-muted)]">Conv. Rate</p>
                <p className="text-sm font-semibold text-[#16A37A] tabular-nums">
                  {member.conversion_rate}%
                </p>
              </div>
            </div>

            <div className="flex items-center justify-between gap-3 border-t border-[var(--border-subtle)] pt-3 text-xs">
              <span className="text-[var(--text-secondary)]">
                Avg response:{" "}
                <strong className="text-[var(--text-primary)]">
                  {member.avg_response_time_mins ? `${member.avg_response_time_mins}m` : "—"}
                </strong>
              </span>
              <FilterDropdown
                value={member.role}
                onChange={(nextRole) =>
                  roleMutation.mutate({ id: member.id, nextRole: nextRole as UserRole })
                }
                options={roleOptions}
                className="h-8 w-[155px] text-xs"
              />
            </div>
          </GlassCard>
        ))}
      </div>

      <Dialog open={inviteOpen} onOpenChange={setInviteOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Add Team Member</DialogTitle>
            <DialogDescription>
              Create a new user account in this workspace (Admin / Manager only).
            </DialogDescription>
          </DialogHeader>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              inviteMutation.mutate()
            }}
            className="space-y-3.5"
          >
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Full Name</label>
              <Input
                placeholder="e.g. Jordan Lee"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Work Email</label>
              <Input
                type="email"
                placeholder="jordan@leadpilot.io"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">
                Initial Password
              </label>
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={8}
                required
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Role</label>
              <Select value={role} onValueChange={(v) => setRole(v as UserRole)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {roleOptions.map((r) => (
                    <SelectItem key={r.value} value={r.value}>
                      {r.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <DialogFooter className="pt-2">
              <Button type="button" variant="secondary" onClick={() => setInviteOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={inviteMutation.isPending}>
                <Plus className="h-4 w-4" />
                {inviteMutation.isPending ? "Adding..." : "Create Member"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </PageContainer>
  )
}
