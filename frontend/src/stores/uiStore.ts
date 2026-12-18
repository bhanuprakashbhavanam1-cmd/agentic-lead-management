import { create } from "zustand"

interface UIState {
  theme: "light" | "dark"
  sidebarCollapsed: boolean
  mobileMenuOpen: boolean
  commandSearchOpen: boolean
  toggleTheme: () => void
  setTheme: (theme: "light" | "dark") => void
  toggleSidebar: () => void
  setSidebarCollapsed: (collapsed: boolean) => void
  setMobileMenuOpen: (open: boolean) => void
  setCommandSearchOpen: (open: boolean) => void
}

export const useUIStore = create<UIState>((set) => ({
  theme: "light",
  sidebarCollapsed: false,
  mobileMenuOpen: false,
  commandSearchOpen: false,
  toggleTheme: () =>
    set((state) => {
      const next = state.theme === "light" ? "dark" : "light"
      document.documentElement.classList.toggle("dark", next === "dark")
      return { theme: next }
    }),
  setTheme: (theme) => {
    document.documentElement.classList.toggle("dark", theme === "dark")
    set({ theme })
  },
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setSidebarCollapsed: (collapsed) => set({ sidebarCollapsed: collapsed }),
  setMobileMenuOpen: (open) => set({ mobileMenuOpen: open }),
  setCommandSearchOpen: (open) => set({ commandSearchOpen: open }),
}))
