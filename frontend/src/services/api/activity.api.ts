import { apiRequest } from "./client"
import type { ActivityEvent, AuditLogRecord, PaginatedResponse } from "@/types"

export const activityApi = {
  list(params?: {
    event_type?: string
    actor?: string
    search?: string
    days?: number
    mask_pii?: boolean
    page?: number
    page_size?: number
  }): Promise<PaginatedResponse<ActivityEvent>> {
    const sp = new URLSearchParams()
    if (params?.event_type && params.event_type !== "all") sp.set("event_type", params.event_type)
    if (params?.actor && params.actor !== "all") sp.set("actor", params.actor)
    if (params?.search) sp.set("search", params.search)
    if (params?.days) sp.set("days", String(params.days))
    if (params?.mask_pii !== undefined) sp.set("mask_pii", String(params.mask_pii))
    if (params?.page) sp.set("page", String(params.page))
    if (params?.page_size) sp.set("page_size", String(params.page_size))
    const qs = sp.toString()
    return apiRequest<PaginatedResponse<ActivityEvent>>(`/activity${qs ? `?${qs}` : ""}`)
  },

  listAuditLogs(params?: {
    entity_type?: string
    action?: string
    page?: number
    page_size?: number
  }): Promise<PaginatedResponse<AuditLogRecord>> {
    const sp = new URLSearchParams()
    if (params?.entity_type && params.entity_type !== "all") sp.set("entity_type", params.entity_type)
    if (params?.action && params.action !== "all") sp.set("action", params.action)
    if (params?.page) sp.set("page", String(params.page))
    if (params?.page_size) sp.set("page_size", String(params.page_size))
    const qs = sp.toString()
    return apiRequest<PaginatedResponse<AuditLogRecord>>(`/audit-logs${qs ? `?${qs}` : ""}`)
  },
}
