import { apiRequest } from "./client"
import type { TeamMember, UserRole } from "@/types"

export const teamApi = {
  list(): Promise<TeamMember[]> {
    return apiRequest<TeamMember[]>("/team")
  },

  invite(payload: {
    full_name: string
    email: string
    role: UserRole
    password?: string
  }): Promise<TeamMember> {
    return apiRequest<TeamMember>("/team", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },

  updateRole(memberId: string, role: UserRole, isActive?: boolean): Promise<TeamMember> {
    return apiRequest<TeamMember>(`/team/${memberId}`, {
      method: "PATCH",
      body: JSON.stringify({ role, is_active: isActive }),
    })
  },
}
