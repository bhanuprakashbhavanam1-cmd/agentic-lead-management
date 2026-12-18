import { apiRequest } from "./client"
import type { Conversation, ConversationMessage } from "@/types"

export const conversationsApi = {
  list(params?: { source?: string; unread_only?: boolean; assigned_to_me?: boolean }): Promise<Conversation[]> {
    const sp = new URLSearchParams()
    if (params?.source && params.source !== "all") sp.set("source", params.source)
    if (params?.unread_only) sp.set("unread_only", "true")
    if (params?.assigned_to_me) sp.set("assigned_to_me", "true")
    const qs = sp.toString()
    return apiRequest<Conversation[]>(`/conversations${qs ? `?${qs}` : ""}`)
  },

  get(conversationId: string): Promise<Conversation> {
    return apiRequest<Conversation>(`/conversations/${conversationId}`)
  },

  sendMessage(
    conversationId: string,
    payload: { content: string; dispatch_external?: boolean; from_ai_draft?: boolean }
  ): Promise<ConversationMessage> {
    return apiRequest<ConversationMessage>(`/conversations/${conversationId}/messages`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },

  generateDraft(conversationId: string): Promise<ConversationMessage> {
    return apiRequest<ConversationMessage>(`/conversations/${conversationId}/draft`, {
      method: "POST",
    })
  },

  markRead(conversationId: string): Promise<{ message: string }> {
    return apiRequest(`/conversations/${conversationId}/read`, { method: "POST" })
  },

  updateStatus(conversationId: string, status: Conversation["status"]): Promise<Conversation> {
    return apiRequest<Conversation>(`/conversations/${conversationId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    })
  },

  recordCustomerReply(
    conversationId: string,
    payload: { content: string; sender_name?: string; sender_email?: string }
  ): Promise<{ message: ConversationMessage; scheduling: Record<string, unknown> }> {
    return apiRequest(`/conversations/${conversationId}/customer-reply`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
}
