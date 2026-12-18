import { useEffect, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { Switch } from "@/components/ui/switch"
import { leadsApi } from "@/services/api/leads.api"
import type { Lead } from "@/types"

interface EditLeadDialogProps {
  lead: Lead | null
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function EditLeadDialog({ lead, open, onOpenChange }: EditLeadDialogProps) {
  const queryClient = useQueryClient()
  const [name, setName] = useState("")
  const [company, setCompany] = useState("")
  const [email, setEmail] = useState("")
  const [phone, setPhone] = useState("")
  const [budget, setBudget] = useState("")
  const [timeline, setTimeline] = useState("")
  const [location, setLocation] = useState("")
  const [requirement, setRequirement] = useState("")
  const [optedOut, setOptedOut] = useState(false)

  useEffect(() => {
    if (!lead) return
    setName(lead.name)
    setCompany(lead.company ?? "")
    setEmail(lead.email ?? "")
    setPhone(lead.phone ?? "")
    setBudget(lead.budget ?? "")
    setTimeline(lead.timeline ?? "")
    setLocation(lead.location ?? "")
    setRequirement(lead.requirement)
    setOptedOut(lead.opted_out)
  }, [lead])

  const updateMutation = useMutation({
    mutationFn: () =>
      leadsApi.update(lead!.id, {
        name,
        company: company || null,
        email: email || null,
        phone: phone || null,
        budget: budget || null,
        timeline: timeline || null,
        location: location || null,
        requirement,
        opted_out: optedOut,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["leads"] })
      queryClient.invalidateQueries({ queryKey: ["lead", lead?.id] })
      toast.success(`Updated lead profile for ${name}`)
      onOpenChange(false)
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to update lead")
    },
  })

  if (!lead) return null

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>Edit Lead — {lead.name}</DialogTitle>
          <DialogDescription>
            Update editable contact and requirement fields. AI qualification and audit fields are protected.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            updateMutation.mutate()
          }}
          className="space-y-3.5"
        >
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Customer Name</label>
              <Input value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Company</label>
              <Input value={company} onChange={(e) => setCompany(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Email</label>
              <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Phone</label>
              <Input value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Budget</label>
              <Input value={budget} onChange={(e) => setBudget(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Timeline</label>
              <Input value={timeline} onChange={(e) => setTimeline(e.target.value)} />
            </div>
            <div className="space-y-1 sm:col-span-2">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Location</label>
              <Input value={location} onChange={(e) => setLocation(e.target.value)} />
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium text-[var(--text-secondary)]">Requirement</label>
            <Textarea value={requirement} onChange={(e) => setRequirement(e.target.value)} required />
          </div>

          <div className="flex items-center justify-between rounded-[12px] border border-[var(--border-subtle)] p-3">
            <div>
              <p className="text-xs font-medium text-[var(--text-primary)]">Contact Opt-Out</p>
              <p className="text-[11px] text-[var(--text-secondary)]">
                Blocks all outbound messaging and AI draft replies
              </p>
            </div>
            <Switch checked={optedOut} onCheckedChange={setOptedOut} />
          </div>

          <DialogFooter>
            <Button type="button" variant="secondary" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={updateMutation.isPending}>
              {updateMutation.isPending ? "Saving..." : "Save Changes"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
