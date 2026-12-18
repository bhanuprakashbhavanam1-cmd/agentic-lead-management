import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { Loader2, Lock, Mail, Sparkles, User } from "lucide-react"
import { toast } from "sonner"
import { AuthLayout } from "@/layouts/AuthLayout"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { authApi } from "@/services/api/auth.api"
import { useAuthStore } from "@/stores/authStore"

export function LoginPage() {
  const navigate = useNavigate()
  const setSession = useAuthStore((s) => s.setSession)

  const [mode, setMode] = useState<"login" | "register">("login")
  const [fullName, setFullName] = useState("")
  const [workspaceName, setWorkspaceName] = useState("LeadPilot Solutions")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorMsg(null)
    setLoading(true)
    try {
      const tokenRes =
        mode === "login"
          ? await authApi.login(email, password)
          : await authApi.register({
              full_name: fullName,
              email,
              password,
              workspace_name: workspaceName,
            })
      setSession(tokenRes)
      toast.success(`Welcome, ${tokenRes.user.full_name}`)
      navigate("/dashboard", { replace: true })
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Authentication failed")
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout>
      <div className="space-y-6">
        <div className="flex items-center gap-3">
          <img src="/logo.svg" alt="LeadPilot AI" className="h-10 w-10 rounded-[12px]" />
          <div>
            <h1 className="text-lg font-semibold text-[var(--text-primary)]">LeadPilot AI</h1>
            <p className="text-xs text-[var(--text-secondary)]">
              {mode === "login"
                ? "Sign in to your Intelligent CRM workspace"
                : "Create initial workspace & administrator account"}
            </p>
          </div>
        </div>

        <div className="flex rounded-[12px] bg-[var(--surface-subtle)] p-1 text-xs font-medium">
          <button
            type="button"
            onClick={() => {
              setMode("login")
              setErrorMsg(null)
            }}
            className={`flex-1 rounded-[9px] py-1.5 transition-colors cursor-pointer ${
              mode === "login"
                ? "bg-[var(--surface-primary)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register")
              setErrorMsg(null)
            }}
            className={`flex-1 rounded-[9px] py-1.5 transition-colors cursor-pointer ${
              mode === "register"
                ? "bg-[var(--surface-primary)] text-[var(--text-primary)] shadow-xs"
                : "text-[var(--text-secondary)]"
            }`}
          >
            Create Account
          </button>
        </div>

        {errorMsg && (
          <div className="rounded-[12px] border border-[#E45B65]/30 bg-[#E45B65]/10 px-3.5 py-2.5 text-xs text-[#E45B65]">
            {errorMsg}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === "register" && (
            <>
              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Full Name
                </label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
                  <Input
                    className="pl-9"
                    placeholder="Alex Rivera"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Workspace Name
                </label>
                <Input
                  placeholder="LeadPilot Solutions"
                  value={workspaceName}
                  onChange={(e) => setWorkspaceName(e.target.value)}
                  required
                />
              </div>
            </>
          )}

          <div className="space-y-1">
            <label className="text-xs font-medium text-[var(--text-secondary)]">Email</label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
              <Input
                type="email"
                className="pl-9"
                placeholder="alex.rivera@leadpilot.io"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium text-[var(--text-secondary)]">Password</label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
              <Input
                type="password"
                className="pl-9"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={8}
                required
              />
            </div>
          </div>

          <Button type="submit" className="w-full" disabled={loading}>
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            {mode === "login" ? "Sign In" : "Create Account & Sign In"}
          </Button>
        </form>
      </div>
    </AuthLayout>
  )
}
