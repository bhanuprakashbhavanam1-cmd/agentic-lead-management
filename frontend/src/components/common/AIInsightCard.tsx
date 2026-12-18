import { useState } from "react"
import { ChevronDown, ChevronUp, Sparkles, CheckCircle2, RefreshCw } from "lucide-react"
import type { Lead } from "@/types"
import { GlassCard } from "./GlassCard"
import { CategoryBadge } from "./StatusBadge"
import { LeadScoreBadge } from "./LeadScoreBadge"
import { ConfidenceIndicator } from "./ConfidenceIndicator"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"

interface AIInsightCardProps {
  lead: Lead
  onReEvaluate?: () => void
  isReEvaluating?: boolean
}

export function AIInsightCard({ lead, onReEvaluate, isReEvaluating }: AIInsightCardProps) {
  const [expanded, setExpanded] = useState(false)
  const signals = lead.qualification_signals?.signals ?? []
  const missingInfo = lead.qualification_signals?.missing_information ?? []

  return (
    <GlassCard variant="glass" className="p-5 border-[#7167F8]/20">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-[11px] bg-[#7167F8]/14 text-[#7167F8]">
            <Sparkles className="h-4.5 w-4.5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                AI Qualification Panel
              </h3>
              <Badge variant="outline" className="text-[10px]">
                {lead.scoring_rule_version}
              </Badge>
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              {lead.ai_model_name ?? "LangGraph Qualification Engine"}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <CategoryBadge category={lead.category} />
          <LeadScoreBadge score={lead.score} size="md" />
          {onReEvaluate && (
            <Button variant="secondary" size="sm" onClick={onReEvaluate} disabled={isReEvaluating}>
              <RefreshCw className={`h-3.5 w-3.5 ${isReEvaluating ? "animate-spin" : ""}`} />
              Re-qualify
            </Button>
          )}
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] px-3.5 py-2.5">
        <span className="text-xs font-medium text-[var(--text-secondary)]">Model Confidence</span>
        <ConfidenceIndicator confidence={lead.confidence} />
      </div>

      <p className="mt-4 text-sm leading-relaxed text-[var(--text-primary)]">
        {lead.qualification_reason ?? lead.requirement}
      </p>

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3">
          <p className="text-xs font-semibold text-[var(--text-secondary)]">Detected Signals</p>
          <ul className="mt-2 space-y-1.5">
            {signals.length === 0 ? (
              <li className="text-xs text-[var(--text-muted)]">No extra signals recorded</li>
            ) : (
              signals.map((item, i) => (
                <li key={i} className="flex items-start gap-2 text-xs text-[var(--text-primary)]">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#7167F8]" />
                  <span>{item}</span>
                </li>
              ))
            )}
          </ul>
        </div>

        <div className="rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3">
          <p className="text-xs font-semibold text-[var(--text-secondary)]">Recommended Next Action</p>
          <p className="mt-2 text-xs font-medium text-[#7167F8]">
            {lead.recommended_action ?? "Review lead scope and assign owner"}
          </p>
          {missingInfo.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {missingInfo.map((m, i) => (
                <Badge key={i} variant="warning">
                  Missing: {m}
                </Badge>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="mt-4 border-t border-[var(--border-subtle)] pt-3">
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="flex w-full items-center justify-between text-xs font-medium text-[#7167F8] hover:underline cursor-pointer"
        >
          <span>Why did AI assign this score?</span>
          {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>

        {expanded && (
          <div className="mt-3 space-y-3 rounded-[12px] bg-[var(--surface-subtle)] p-3.5 text-xs">
            <p className="text-[var(--text-primary)] leading-relaxed">
              {lead.qualification_reason ?? "Evaluated by deterministic scoring engine."}
            </p>
            <div className="grid gap-2 sm:grid-cols-3">
              <div>
                <p className="font-semibold text-[var(--text-secondary)]">Budget Profile</p>
                <p className="mt-1 text-[var(--text-primary)]">• {lead.budget ?? "Not specified"}</p>
              </div>
              <div>
                <p className="font-semibold text-[var(--text-secondary)]">Timeline Window</p>
                <p className="mt-1 text-[var(--text-primary)]">• {lead.timeline ?? "Flexible"}</p>
              </div>
              <div>
                <p className="font-semibold text-[var(--text-secondary)]">Decision Maker</p>
                <p className="mt-1 text-[var(--text-primary)]">• {lead.decision_maker_status}</p>
              </div>
            </div>
          </div>
        )}
      </div>
    </GlassCard>
  )
}
