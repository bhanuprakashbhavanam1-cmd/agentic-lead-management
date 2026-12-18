import { apiRequest } from "./client"
import type { ApprovalRequest } from "@/types"

export const approvalsApi = {
  list(params?: { status?: string; approval_type?: string }): Promise<ApprovalRequest[]> {
    const sp = new URLSearchParams()
    if (params?.status && params.status !== "all") sp.set("status", params.status)
    if (params?.approval_type && params.approval_type !== "all") {
      sp.set("approval_type", params.approval_type)
    }
    const qs = sp.toString()
    return apiRequest<ApprovalRequest[]>(`/approvals${qs ? `?${qs}` : ""}`)
  },

  approve(
    approvalId: string,
    payload: {
      decision_reason?: string
      edited_response?: string
      edited_subject?: string
      selected_slot_id?: string
      dispatch_message?: boolean
    } = {}
  ): Promise<ApprovalRequest> {
    return apiRequest<ApprovalRequest>(`/approvals/${approvalId}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },

  reject(
    approvalId: string,
    payload: { decision_reason?: string } = {}
  ): Promise<ApprovalRequest> {
    return apiRequest<ApprovalRequest>(`/approvals/${approvalId}/reject`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },

  requestMoreInfo(
    approvalId: string,
    payload: { decision_reason?: string } = {}
  ): Promise<ApprovalRequest> {
    return apiRequest<ApprovalRequest>(`/approvals/${approvalId}/needs-info`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },

  editResponse(approvalId: string, suggestedResponse: string): Promise<ApprovalRequest> {
    return apiRequest<ApprovalRequest>(`/approvals/${approvalId}/edit`, {
      method: "POST",
      body: JSON.stringify({ suggested_response: suggestedResponse }),
    })
  },

  assign(approvalId: string, assignedToId: string): Promise<ApprovalRequest> {
    return apiRequest<ApprovalRequest>(`/approvals/${approvalId}/assign`, {
      method: "POST",
      body: JSON.stringify({ assigned_to_id: assignedToId }),
    })
  },

  regenerate(approvalId: string): Promise<ApprovalRequest> {
    return apiRequest<ApprovalRequest>(`/approvals/${approvalId}/regenerate`, {
      method: "POST",
    })
  },
}
