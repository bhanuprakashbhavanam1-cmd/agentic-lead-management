import { create } from "zustand"
import type { AuthUser, TokenResponse } from "@/types"

const STORAGE_KEY = "leadpilot_auth_session"

interface PersistedSession {
  accessToken: string
  refreshToken: string
  user: AuthUser
}

function loadSession(): PersistedSession | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    return JSON.parse(raw) as PersistedSession
  } catch {
    return null
  }
}

interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  user: AuthUser | null
  setSession: (data: TokenResponse) => void
  setUser: (user: AuthUser) => void
  clearSession: () => void
}

const initial = loadSession()

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: initial?.accessToken ?? null,
  refreshToken: initial?.refreshToken ?? null,
  user: initial?.user ?? null,

  setSession: (data) => {
    const session: PersistedSession = {
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      user: data.user,
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(session))
    set({
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      user: data.user,
    })
  },

  setUser: (user) =>
    set((s) => {
      if (s.accessToken && s.refreshToken) {
        localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({ accessToken: s.accessToken, refreshToken: s.refreshToken, user })
        )
      }
      return { user }
    }),

  clearSession: () => {
    localStorage.removeItem(STORAGE_KEY)
    set({ accessToken: null, refreshToken: null, user: null })
  },
}))
