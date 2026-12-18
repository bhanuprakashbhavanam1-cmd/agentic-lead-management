import { format } from "date-fns"
import { Bot, Check, CheckCheck, Mail, Send, ShieldCheck, Sparkles, User } from "lucide-react"
import type { ConversationMessage as MessageType } from "@/types"
import { cn } from "@/lib/utils"

interface ConversationMessageProps {
  message: MessageType
  onUseDraft?: (content: string) => void
  onApproveAndSendEmail?: (messageId: string) => void
  onOpenApprovals?: () => void
}

export function ConversationMessage({
  message,
  onUseDraft,
  onApproveAndSendEmail,
  onOpenApprovals,
}: ConversationMessageProps) {
  const isCustomer = message.sender_type === "customer"
  const isAIDraft = message.sender_type === "ai_draft"
  const isConfirmationEmail = message.message_type === "confirmation_email"
  const isClarificationDraft = message.message_type === "clarification_draft"

  return (
    <div
      className={cn(
        "flex flex-col gap-1 max-w-[85%]",
        isCustomer ? "self-start items-start" : "self-end items-end"
      )}
    >
      <div className="flex items-center gap-1.5 px-1 text-[11px] text-[var(--text-muted)]">
        {isAIDraft ? (
          isConfirmationEmail ? (
            <Mail className="h-3 w-3 text-[#16A37A]" />
          ) : (
            <Sparkles className="h-3 w-3 text-[#7167F8]" />
          )
        ) : isCustomer ? (
          <User className="h-3 w-3" />
        ) : (
          <Bot className="h-3 w-3 text-[#16A37A]" />
        )}
        <span className="font-medium text-[var(--text-secondary)]">{message.sender_name}</span>
        {(isConfirmationEmail || isClarificationDraft) && (
          <span className="rounded bg-[var(--surface-subtle)] px-1.5 py-0.2 text-[10px] font-medium">
            {isConfirmationEmail ? "Confirmation Email" : "Clarification Draft"}
          </span>
        )}
        <span>·</span>
        <span>{format(new Date(message.created_at), "HH:mm")}</span>
      </div>

      <div
        className={cn(
          "rounded-[16px] px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap",
          isCustomer &&
            "rounded-tl-[4px] border border-[var(--border-subtle)] bg-[var(--surface-primary)] text-[var(--text-primary)] shadow-xs",
          message.sender_type === "human" &&
            "rounded-tr-[4px] bg-[#7167F8] text-white shadow-[0_4px_14px_rgba(113,103,248,0.24)]",
          isAIDraft &&
            "rounded-tr-[4px] border border-dashed border-[#7167F8]/50 bg-[#7167F8]/8 text-[var(--text-primary)]"
        )}
      >
        {message.subject && (
          <p className="mb-1.5 border-b border-[var(--border-subtle)]/70 pb-1 text-xs font-semibold">
            Subject: {message.subject}
          </p>
        )}
        {message.content}
        {isAIDraft && (
          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-[#7167F8]/20 pt-2">
            <span className="text-[11px] font-medium text-[#7167F8]">
              {isConfirmationEmail
                ? `Email Draft (${message.delivery_status.replace(/_/g, " ")}) — Approval required`
                : "AI Draft — Review & edit before sending"}
            </span>
            <div className="flex items-center gap-1.5">
              {isConfirmationEmail &&
                message.delivery_status === "pending_approval" &&
                onOpenApprovals && (
                  <button
                    type="button"
                    onClick={onOpenApprovals}
                    className="inline-flex items-center gap-1 rounded-lg border border-[#7167F8]/35 px-2 py-1 text-[11px] font-semibold text-[#7167F8] hover:bg-[#7167F8]/10 cursor-pointer"
                  >
                    <ShieldCheck className="h-3 w-3" />
                    Review
                  </button>
                )}
              {isConfirmationEmail &&
                message.delivery_status === "pending_approval" &&
                onApproveAndSendEmail && (
                  <button
                    type="button"
                    onClick={() => onApproveAndSendEmail(message.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-[#16A37A] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#128A66] cursor-pointer"
                  >
                    <Send className="h-3 w-3" />
                    Approve & Send
                  </button>
                )}
              {onUseDraft && !isConfirmationEmail && (
                <button
                  type="button"
                  onClick={() => onUseDraft(message.content)}
                  className="rounded-lg bg-[#7167F8] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#5E54EB] cursor-pointer"
                >
                  Load into Composer
                </button>
              )}
            </div>
          </div>
        )}
      </div>

      {message.sender_type === "human" && (
        <div className="flex items-center gap-1 px-1 text-[10px] text-[var(--text-muted)]">
          {message.delivery_status === "sent" ? (
            <CheckCheck className="h-3 w-3 text-[#5595E8]" />
          ) : (
            <Check className="h-3 w-3" />
          )}
          <span>{message.delivery_status}</span>
        </div>
      )}
    </div>
  )
}
