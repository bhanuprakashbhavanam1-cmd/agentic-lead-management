import { apiRequest } from "./client"
import type {
  Appointment,
  AppointmentSlot,
  ConversationMessage,
  GoogleCalendarInfo,
  GoogleCalendarStatus,
  NotificationListResponse,
  AppNotification,
} from "@/types"

export const googleCalendarApi = {
  getStatus(): Promise<GoogleCalendarStatus> {
    return apiRequest<GoogleCalendarStatus>("/integrations/google-calendar/status")
  },

  connect(): Promise<{ authorization_url: string; state: string }> {
    return apiRequest<{ authorization_url: string; state: string }>(
      "/integrations/google-calendar/connect"
    )
  },

  listCalendars(): Promise<GoogleCalendarInfo[]> {
    return apiRequest<GoogleCalendarInfo[]>("/integrations/google-calendar/calendars")
  },

  selectCalendar(calendar_id: string, calendar_name?: string): Promise<GoogleCalendarStatus> {
    return apiRequest<GoogleCalendarStatus>("/integrations/google-calendar/select-calendar", {
      method: "POST",
      body: JSON.stringify({ calendar_id, calendar_name }),
    })
  },

  disconnect(): Promise<GoogleCalendarStatus> {
    return apiRequest<GoogleCalendarStatus>("/integrations/google-calendar/disconnect", {
      method: "DELETE",
    })
  },
}

export const appointmentsApi = {
  list(params?: {
    status?: string
    lead_id?: string
    conversation_id?: string
  }): Promise<Appointment[]> {
    const sp = new URLSearchParams()
    if (params?.status && params.status !== "all") sp.set("status", params.status)
    if (params?.lead_id) sp.set("lead_id", params.lead_id)
    if (params?.conversation_id) sp.set("conversation_id", params.conversation_id)
    const qs = sp.toString()
    return apiRequest<Appointment[]>(`/appointments${qs ? `?${qs}` : ""}`)
  },

  get(appointmentId: string): Promise<Appointment> {
    return apiRequest<Appointment>(`/appointments/${appointmentId}`)
  },

  availability(appointmentId: string): Promise<AppointmentSlot[]> {
    return apiRequest<AppointmentSlot[]>(`/appointments/${appointmentId}/availability`)
  },

  searchSlots(
    appointmentId: string,
    payload: {
      preferred_date?: string
      preferred_start_time?: string
      preferred_end_time?: string
      timezone?: string
      duration_minutes?: number
      search_alternative_days?: number
    } = {}
  ): Promise<Appointment> {
    return apiRequest<Appointment>(`/appointments/${appointmentId}/search-slots`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },

  selectSlot(appointmentId: string, slotId: string): Promise<Appointment> {
    return apiRequest<Appointment>(`/appointments/${appointmentId}/select-slot`, {
      method: "POST",
      body: JSON.stringify({ slot_id: slotId }),
    })
  },

  reschedule(
    appointmentId: string,
    payload: {
      preferred_date?: string
      preferred_start_time?: string
      preferred_end_time?: string
      timezone?: string
      duration_minutes?: number
      reason?: string
    }
  ): Promise<Appointment> {
    return apiRequest<Appointment>(`/appointments/${appointmentId}/reschedule`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },

  cancel(appointmentId: string, reason: string): Promise<Appointment> {
    return apiRequest<Appointment>(`/appointments/${appointmentId}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    })
  },

  reconcileMeet(appointmentId: string): Promise<Appointment> {
    return apiRequest<Appointment>(`/appointments/${appointmentId}/reconcile-meet`, {
      method: "POST",
    })
  },
}

export const notificationsApi = {
  list(params?: { unread_only?: boolean; limit?: number }): Promise<NotificationListResponse> {
    const sp = new URLSearchParams()
    if (params?.unread_only) sp.set("unread_only", "true")
    if (params?.limit) sp.set("limit", String(params.limit))
    const qs = sp.toString()
    return apiRequest<NotificationListResponse>(`/notifications${qs ? `?${qs}` : ""}`)
  },

  markRead(notificationId: string): Promise<AppNotification> {
    return apiRequest<AppNotification>(`/notifications/${notificationId}/read`, {
      method: "PATCH",
    })
  },

  markAllRead(): Promise<{ message: string }> {
    return apiRequest<{ message: string }>("/notifications/read-all", {
      method: "PATCH",
    })
  },
}

export const messagesApi = {
  approveAndSend(
    messageId: string,
    payload: { subject?: string; content?: string; decision_reason?: string } = {}
  ): Promise<ConversationMessage> {
    return apiRequest<ConversationMessage>(`/messages/${messageId}/approve-and-send`, {
      method: "POST",
      body: JSON.stringify(payload),
    })
  },
}
