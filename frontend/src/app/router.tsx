import { createBrowserRouter, Navigate, Outlet } from "react-router-dom"
import { DashboardLayout } from "@/layouts/DashboardLayout"
import { DashboardPage } from "@/features/dashboard/DashboardPage"
import { LeadsPage } from "@/features/leads/LeadsPage"
import { LeadDetailsPage } from "@/features/leads/LeadDetailsPage"
import { ConversationsPage } from "@/features/conversations/ConversationsPage"
import { ApprovalsPage } from "@/features/approvals/ApprovalsPage"
import { AppointmentsPage } from "@/features/appointments/AppointmentsPage"
import { AutomationPage } from "@/features/automation/AutomationPage"
import { ActivityPage } from "@/features/activity/ActivityPage"
import { AnalyticsPage } from "@/features/analytics/AnalyticsPage"
import { TeamPage } from "@/features/team/TeamPage"
import { SettingsPage } from "@/features/settings/SettingsPage"
import { LoginPage } from "@/features/auth/LoginPage"
import { useAuthStore } from "@/stores/authStore"

function ProtectedRoute() {
  const accessToken = useAuthStore((s) => s.accessToken)
  if (!accessToken) {
    return <Navigate to="/login" replace />
  }
  return <Outlet />
}

export const router = createBrowserRouter([
  {
    path: "/login",
    element: <LoginPage />,
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        path: "/",
        element: <DashboardLayout />,
        children: [
          { index: true, element: <Navigate to="/dashboard" replace /> },
          { path: "dashboard", element: <DashboardPage /> },
          { path: "leads", element: <LeadsPage /> },
          { path: "leads/:id", element: <LeadDetailsPage /> },
          { path: "conversations", element: <ConversationsPage /> },
          { path: "approvals", element: <ApprovalsPage /> },
          { path: "appointments", element: <AppointmentsPage /> },
          { path: "automation", element: <AutomationPage /> },
          { path: "activity", element: <ActivityPage mode="activity" /> },
          { path: "audit-logs", element: <ActivityPage mode="audit" /> },
          { path: "analytics", element: <AnalyticsPage /> },
          { path: "team", element: <TeamPage /> },
          { path: "settings", element: <SettingsPage /> },
          { path: "*", element: <Navigate to="/dashboard" replace /> },
        ],
      },
    ],
  },
])
