import { useState } from "react"
import { Paperclip, Send, Smile, Sparkles, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"

interface MessageComposerProps {
  value: string
  onChange: (value: string) => void
  onSend: () => void
  onGenerateAIDraft: () => void
  isAIDraftLoaded: boolean
  disabled?: boolean
  isSending?: boolean
  isDrafting?: boolean
}

const quickEmojis = ["👋", "🚀", "✅", "📅", "💡", "🙏", "🤝", "⚡"]

export function MessageComposer({
  value,
  onChange,
  onSend,
  onGenerateAIDraft,
  isAIDraftLoaded,
  disabled = false,
  isSending = false,
  isDrafting = false,
}: MessageComposerProps) {
  const [attachmentName, setAttachmentName] = useState<string | null>(null)

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      if (value.trim() && !disabled && !isSending) onSend()
    }
  }

  return (
    <div className="border-t border-[var(--border-subtle)] bg-[var(--surface-primary)] p-3 sm:p-4">
      {disabled && (
        <div className="mb-2 rounded-[10px] border border-[#E45B65]/25 bg-[#E45B65]/8 px-3 py-1.5 text-xs font-medium text-[#E45B65]">
          This contact has opted out. Outbound messaging and automated drafting are blocked.
        </div>
      )}

      {isAIDraftLoaded && !disabled && (
        <div className="mb-2 flex items-center justify-between rounded-[10px] border border-[#7167F8]/25 bg-[#7167F8]/8 px-3 py-1.5 text-xs text-[#7167F8]">
          <span className="flex items-center gap-1.5 font-medium">
            <Sparkles className="h-3.5 w-3.5" />
            AI Draft loaded — review and edit before sending.
          </span>
        </div>
      )}

      {attachmentName && (
        <div className="mb-2 inline-flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-subtle)] px-2.5 py-1 text-xs">
          <Paperclip className="h-3 w-3 text-[#7167F8]" />
          <span>{attachmentName}</span>
          <button
            type="button"
            onClick={() => setAttachmentName(null)}
            className="text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <X className="h-3 w-3" />
          </button>
        </div>
      )}

      <Textarea
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder={disabled ? "Messaging disabled (opted out)" : "Write a reply..."}
        className="min-h-[76px] resize-none border-0 bg-[var(--surface-subtle)]/55 focus-visible:ring-1"
      />

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            disabled={disabled}
            title="Attach file reference"
            onClick={() => setAttachmentName("Solutions_Scope_Brief.pdf")}
          >
            <Paperclip className="h-4 w-4" />
          </Button>

          <Popover>
            <PopoverTrigger asChild>
              <Button type="button" variant="ghost" size="icon" className="h-8 w-8" disabled={disabled}>
                <Smile className="h-4 w-4" />
              </Button>
            </PopoverTrigger>
            <PopoverContent align="start" className="w-auto p-2">
              <div className="flex gap-1">
                {quickEmojis.map((em) => (
                  <button
                    key={em}
                    type="button"
                    onClick={() => onChange(`${value}${em}`)}
                    className="rounded-lg p-1.5 text-base hover:bg-[var(--surface-subtle)] cursor-pointer"
                  >
                    {em}
                  </button>
                ))}
              </div>
            </PopoverContent>
          </Popover>

          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={disabled || isDrafting}
            onClick={onGenerateAIDraft}
          >
            <Sparkles className="h-3.5 w-3.5 text-[#7167F8]" />
            {isDrafting ? "Drafting..." : "AI Draft"}
          </Button>
        </div>

        <Button
          type="button"
          size="sm"
          disabled={disabled || isSending || !value.trim()}
          onClick={() => {
            onSend()
            setAttachmentName(null)
          }}
        >
          <Send className="h-3.5 w-3.5" />
          {isSending ? "Sending..." : "Send Reply"}
        </Button>
      </div>
    </div>
  )
}
