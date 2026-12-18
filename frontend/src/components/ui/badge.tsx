import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium transition-colors",
  {
    variants: {
      variant: {
        default: "bg-[#7167F8]/12 text-[#7167F8] dark:bg-[#7167F8]/20 dark:text-[#A78BFA]",
        secondary: "bg-[var(--surface-subtle)] text-[var(--text-secondary)]",
        success: "bg-[#16A37A]/12 text-[#16A37A] dark:bg-[#16A37A]/20 dark:text-[#34D399]",
        warning: "bg-[#E9A23B]/14 text-[#B87514] dark:bg-[#E9A23B]/20 dark:text-[#FBBF24]",
        danger: "bg-[#E45B65]/12 text-[#D13B47] dark:bg-[#E45B65]/20 dark:text-[#F87171]",
        info: "bg-[#5595E8]/12 text-[#3B7BD4] dark:bg-[#5595E8]/20 dark:text-[#7CB3F5]",
        outline: "border border-[var(--border-subtle)] text-[var(--text-secondary)]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />
}

export { Badge, badgeVariants }
