import { apiRequest } from "./client"
import type {
  ActivityEvent,
  Conversation,
  Lead,
  LeadCreatePayload,
  LeadCreateResponse,
  LeadNote,
  LeadStatus,
  LeadUpdatePayload,
  PaginatedResponse,
} from "@/types"

export interface LeadListParams {
  search?: string
  source?: string
  category?: string
  status?: string
  owner_id?: string
  days?: number
  sort_by?: string
  sort_dir?: "asc" | "desc"
  page?: number
  page_size?: number
}

function buildQuery(params: LeadListParams): string {
  const sp = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "" && v !== "all") {
      sp.set(k, String(v))
    }
  })
  const qs = sp.toString()
  return qs ? `?${qs}` : ""
}

export const leadsApi = {
  list(params: LeadListParams = {}): Promise<PaginatedResponse<Lead>> {
    return apiRequest<PaginatedResponse<Lead>>(`/leads${buildQuery(params)}`)
  },

  get(leadId: string): Promise<Lead> {
    return apiRequest<Lead>(`/leads/${leadId}`)
  },

  create(payload: LeadCreatePayload): Promise<LeadCreateResponse> {
    return apiRequest<LeadCreateResponse>("/leads", {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },

  update(leadId: string, payload: LeadUpdatePayload): Promise<Lead> {
    return apiRequest<Lead>(`/leads/${leadId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    })
  },

  qualify(leadId: string): Promise<Lead> {
    return apiRequest<Lead>(`/leads/${leadId}/qualify`, { method: "POST" })
  },

  assign(leadId: string, ownerId: string): Promise<Lead> {
    return apiRequest<Lead>(`/leads/${leadId}/assign`, {
      method: "POST",
      body: JSON.stringify({ owner_id: ownerId }),
    })
  },

  changeStatus(leadId: string, status: LeadStatus, reason?: string): Promise<Lead> {
    return apiRequest<Lead>(`/leads/${leadId}/change-status`, {
      method: "POST",
      body: JSON.stringify({ status, reason }),
    })
  },

  getActivities(leadId: string): Promise<ActivityEvent[]> {
    return apiRequest<ActivityEvent[]>(`/leads/${leadId}/activities`)
  },

  getConversations(leadId: string): Promise<Conversation[]> {
    return apiRequest<Conversation[]>(`/leads/${leadId}/conversations`)
  },

  addNote(leadId: string, content: string): Promise<LeadNote> {
    return apiRequest<LeadNote>(`/leads/${leadId}/notes`, {
      method: "POST",
      body: JSON.stringify({ content }),
    })
  },

  editNote(leadId: string, noteId: string, content: string): Promise<LeadNote> {
    return apiRequest<LeadNote>(`/leads/${leadId}/notes/${noteId}`, {
      method: "PATCH",
      body: JSON.stringify({ content }),
    })
  },

  deleteNote(leadId: string, noteId: string): Promise<{ message: string }> {
    return apiRequest(`/leads/${leadId}/notes/${noteId}`, { method: "DELETE" })
  },
}
