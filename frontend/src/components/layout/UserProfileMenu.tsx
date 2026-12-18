import { useNavigate } from "react-router-dom"
import { LogOut, Moon, Settings, Shield, Sun, User } from "lucide-react"
import { toast } from "sonner"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useUIStore } from "@/stores/uiStore"
import { useAuthStore } from "@/stores/authStore"
import { authApi } from "@/services/api/auth.api"
import { getInitials } from "@/lib/utils"

export function UserProfileMenu() {
  const navigate = useNavigate()
  const { theme, toggleTheme } = useUIStore()
  const { user, refreshToken, clearSession } = useAuthStore()

  const displayName = user?.full_name ?? "User"
  const displayEmail = user?.email ?? ""
  const displayRole = user?.role?.replace("_", " ") ?? "member"

  const handleLogout = async () => {
    try {
      await authApi.logout(refreshToken)
    } catch {
      // Clear local session regardless
    }
    clearSession()
    toast.success("Signed out")
    navigate("/login", { replace: true })
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          className="flex items-center gap-2.5 rounded-[12px] border border-[var(--border-subtle)] bg-[var(--surface-primary)]/85 py-1 pl-1.5 pr-2.5 transition-colors hover:bg-[var(--surface-subtle)] cursor-pointer"
        >
          <div className="flex h-7 w-7 items-center justify-center rounded-[9px] bg-gradient-to-br from-[#7167F8] to-[#A78BFA] text-xs font-semibold text-white">
            {getInitials(displayName)}
          </div>
          <div className="hidden text-left sm:block">
            <p className="text-xs font-semibold leading-none text-[var(--text-primary)]">
              {displayName}
            </p>
            <p className="mt-0.5 text-[10px] capitalize leading-none text-[var(--text-secondary)]">
              {displayRole}
            </p>
          </div>
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel>
          <p className="text-xs font-semibold text-[var(--text-primary)]">{displayName}</p>
          <p className="text-[11px] font-normal text-[var(--text-secondary)]">{displayEmail}</p>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={() => navigate("/team")}>
          <User className="h-4 w-4 text-[var(--text-secondary)]" />
          Team & Workspace
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => navigate("/approvals")}>
          <Shield className="h-4 w-4 text-[var(--text-secondary)]" />
          Approval Queue
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => navigate("/settings")}>
          <Settings className="h-4 w-4 text-[var(--text-secondary)]" />
          Settings
        </DropdownMenuItem>
        <DropdownMenuItem onClick={toggleTheme}>
          {theme === "light" ? (
            <Moon className="h-4 w-4 text-[var(--text-secondary)]" />
          ) : (
            <Sun className="h-4 w-4 text-[var(--text-secondary)]" />
          )}
          Switch to {theme === "light" ? "Dark" : "Light"} Mode
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={handleLogout} className="text-[#E45B65]">
          <LogOut className="h-4 w-4" />
          Sign Out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
