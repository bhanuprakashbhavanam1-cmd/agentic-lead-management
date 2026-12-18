import * as React from "react"
import { cn } from "@/lib/utils"

interface GlassCardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: "glass" | "solid"
  hoverable?: boolean
}

export function GlassCard({
  className,
  variant = "glass",
  hoverable = false,
  children,
  ...props
}: GlassCardProps) {
  return (
    <div
      className={cn(
        "rounded-[18px] transition-all duration-200",
        variant === "glass" ? "glass-surface" : "solid-surface",
        hoverable &&
          "hover:-translate-y-0.5 hover:border-[#7167F8]/35 hover:shadow-[0_12px_36px_rgba(113,103,248,0.09)]",
        className
      )}
      {...props}
    >
      {children}
    </div>
  )
}
