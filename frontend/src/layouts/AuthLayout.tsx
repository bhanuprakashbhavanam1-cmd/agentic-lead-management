import type { ReactNode } from "react"

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="macos-ambient-bg flex min-h-screen items-center justify-center p-6">
      <div className="glass-surface-strong w-full max-w-md rounded-[22px] p-8">{children}</div>
    </div>
  )
}
