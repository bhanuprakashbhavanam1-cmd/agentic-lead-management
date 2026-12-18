import { Outlet } from "react-router-dom"
import { AppSidebar } from "@/components/layout/AppSidebar"
import { TopNavigation } from "@/components/layout/TopNavigation"
import { CommandSearchDialog } from "@/components/layout/CommandSearchDialog"

export function DashboardLayout() {
  return (
    <div className="macos-ambient-bg flex h-screen w-full overflow-hidden">
      <AppSidebar />
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <TopNavigation />
        <main className="flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
      <CommandSearchDialog />
    </div>
  )
}
