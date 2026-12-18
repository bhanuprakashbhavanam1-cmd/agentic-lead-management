import { useState } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { z } from "zod"
import { AlertTriangle, Loader2, Sparkles } from "lucide-react"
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { leadsApi } from "@/services/api/leads.api"
import type { Lead, LeadCreateResponse, LeadSource } from "@/types"
import { CategoryBadge } from "@/components/common/StatusBadge"
import { LeadScoreBadge } from "@/components/common/LeadScoreBadge"
import { ConfidenceIndicator } from "@/components/common/ConfidenceIndicator"

const leadSchema = z.object({
  name: z.string().trim().min(2, "Customer name is required"),
  email: z.string().trim().email("Enter a valid email address"),
  phone: z.string().trim().min(6, "Phone number is required"),
  source: z.enum(["Website", "Instagram"]),
  company: z.string().trim().min(2, "Company name is required"),
  requirement: z.string().trim().min(8, "Describe the customer's requirement"),
  budget: z.string().trim().min(2, "Provide an estimated budget or TBD"),
  timeline: z.string().trim().min(2, "Provide a target timeline"),
  location: z.string().trim().min(2, "Location is required"),
})

type LeadFormValues = z.infer<typeof leadSchema>

interface AddLeadModalProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  onLeadCreated?: (lead: Lead) => void
}

export function AddLeadModal({ open, onOpenChange, onLeadCreated }: AddLeadModalProps) {
  const queryClient = useQueryClient()
  const [createdResponse, setCreatedResponse] = useState<LeadCreateResponse | null>(null)

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    reset,
    formState: { errors },
  } = useForm<LeadFormValues>({
    resolver: zodResolver(leadSchema),
    defaultValues: {
      source: "Website",
      budget: "",
      timeline: "",
      location: "",
    },
  })

  const sourceValue = watch("source")

  const createMutation = useMutation({
    mutationFn: (values: LeadFormValues) =>
      leadsApi.create({
        ...values,
        preferred_channel: values.source === "Instagram" ? "Instagram DM" : "Email",
        run_qualification_async: false,
      }),
    onSuccess: (res) => {
      setCreatedResponse(res)
      queryClient.invalidateQueries({ queryKey: ["leads"] })
      queryClient.invalidateQueries({ queryKey: ["analytics"] })
      queryClient.invalidateQueries({ queryKey: ["approvals"] })
      queryClient.invalidateQueries({ queryKey: ["activity"] })
      queryClient.invalidateQueries({ queryKey: ["automation"] })
      queryClient.invalidateQueries({ queryKey: ["conversations"] })
      toast.success(
        `Lead ${res.lead.name} qualified as ${res.lead.category.toUpperCase()} (${res.lead.score}/100)`
      )
      onLeadCreated?.(res.lead)
    },
    onError: (err) => {
      toast.error(err instanceof Error ? err.message : "Failed to create lead")
    },
  })

  const handleClose = (nextOpen: boolean) => {
    if (!nextOpen) {
      setCreatedResponse(null)
      reset()
    }
    onOpenChange(nextOpen)
  }

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <span>Add New Lead</span>
            <span className="rounded-full bg-[#7167F8]/12 px-2 py-0.5 text-[11px] font-medium text-[#7167F8]">
              LangGraph Qualification
            </span>
          </DialogTitle>
          <DialogDescription>
            Persist a new lead in PostgreSQL and run AI qualification & deterministic scoring.
          </DialogDescription>
        </DialogHeader>

        {createMutation.isPending ? (
          <div className="flex items-center gap-3 rounded-[14px] border border-[#7167F8]/25 bg-[#7167F8]/6 p-5 my-4">
            <Loader2 className="h-5 w-5 animate-spin text-[#7167F8]" />
            <div>
              <p className="text-sm font-semibold text-[var(--text-primary)]">
                Running LangGraph Qualification Workflow...
              </p>
              <p className="text-xs text-[var(--text-secondary)]">
                Extracting requirements, validating structured output, and applying scoring rules
              </p>
            </div>
          </div>
        ) : createdResponse ? (
          <div className="space-y-4 py-2">
            {createdResponse.potential_duplicates.length > 0 && (
              <div className="flex items-start gap-2 rounded-[12px] border border-[#E9A23B]/35 bg-[#E9A23B]/10 p-3 text-xs">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#E9A23B]" />
                <div>
                  <p className="font-semibold text-[var(--text-primary)]">
                    Potential duplicate lead detected
                  </p>
                  <p className="text-[var(--text-secondary)]">
                    Matched {createdResponse.potential_duplicates[0].name} (
                    {createdResponse.potential_duplicates[0].match_reason}).
                  </p>
                </div>
              </div>
            )}

            <div className="rounded-[16px] border border-[#16A37A]/25 bg-[#16A37A]/6 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-[#7167F8]" />
                  <span className="text-sm font-semibold text-[var(--text-primary)]">
                    Qualification Result ({createdResponse.lead.lead_code})
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <CategoryBadge category={createdResponse.lead.category} />
                  <LeadScoreBadge score={createdResponse.lead.score} />
                </div>
              </div>
              <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
                {createdResponse.lead.qualification_reason}
              </p>
              <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-2.5">
                <span className="text-xs text-[var(--text-secondary)]">Confidence</span>
                <ConfidenceIndicator confidence={createdResponse.lead.confidence} />
              </div>
              {createdResponse.lead.recommended_action && (
                <p className="text-xs font-medium text-[#7167F8]">
                  Recommended action: {createdResponse.lead.recommended_action}
                </p>
              )}
            </div>
            <DialogFooter>
              <Button variant="secondary" onClick={() => handleClose(false)}>
                Done
              </Button>
            </DialogFooter>
          </div>
        ) : (
          <form onSubmit={handleSubmit((v) => createMutation.mutate(v))} className="space-y-3.5">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Customer Name *
                </label>
                <Input placeholder="e.g. Jordan Blake" {...register("name")} />
                {errors.name && (
                  <p className="text-[11px] text-[#E45B65]">{errors.name.message}</p>
                )}
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Company *
                </label>
                <Input placeholder="e.g. Apex Cloud Systems" {...register("company")} />
                {errors.company && (
                  <p className="text-[11px] text-[#E45B65]">{errors.company.message}</p>
                )}
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Email *
                </label>
                <Input type="email" placeholder="jordan@company.com" {...register("email")} />
                {errors.email && (
                  <p className="text-[11px] text-[#E45B65]">{errors.email.message}</p>
                )}
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Phone *
                </label>
                <Input placeholder="+1 (512) 555-0192" {...register("phone")} />
                {errors.phone && (
                  <p className="text-[11px] text-[#E45B65]">{errors.phone.message}</p>
                )}
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Lead Source *
                </label>
                <Select
                  value={sourceValue}
                  onValueChange={(v) => setValue("source", v as LeadSource)}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Website">Website</SelectItem>
                    <SelectItem value="Instagram">Instagram</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Location *
                </label>
                <Input placeholder="San Francisco, CA" {...register("location")} />
                {errors.location && (
                  <p className="text-[11px] text-[#E45B65]">{errors.location.message}</p>
                )}
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Estimated Budget *
                </label>
                <Input placeholder="e.g. $30,000" {...register("budget")} />
                {errors.budget && (
                  <p className="text-[11px] text-[#E45B65]">{errors.budget.message}</p>
                )}
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Target Timeline *
                </label>
                <Input placeholder="e.g. Immediate / 3 weeks" {...register("timeline")} />
                {errors.timeline && (
                  <p className="text-[11px] text-[#E45B65]">{errors.timeline.message}</p>
                )}
              </div>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">
                Customer Requirement *
              </label>
              <Textarea
                placeholder="Describe what the customer wants built..."
                {...register("requirement")}
              />
              {errors.requirement && (
                <p className="text-[11px] text-[#E45B65]">{errors.requirement.message}</p>
              )}
            </div>

            <DialogFooter className="pt-2">
              <Button type="button" variant="secondary" onClick={() => handleClose(false)}>
                Cancel
              </Button>
              <Button type="submit">
                <Sparkles className="h-4 w-4" />
                Save & Qualify Lead
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}
