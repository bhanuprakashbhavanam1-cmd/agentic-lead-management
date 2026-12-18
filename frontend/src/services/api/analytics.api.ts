import { apiRequest } from "./client"
import type { AnalyticsOverview } from "@/types"

export const analyticsApi = {
  overview(): Promise<AnalyticsOverview> {
    return apiRequest<AnalyticsOverview>("/analytics/overview")
  },

  leadsOverTime(days = 30): Promise<Array<{ date: string; instagram: number; website: number; total: number }>> {
    return apiRequest(`/analytics/leads-over-time?days=${days}`)
  },

  sourcePerformance(): Promise<
    Array<{ source: string; total_leads: number; qualified_leads: number; conversion_rate: number; avg_score: number }>
  > {
    return apiRequest("/analytics/source-performance")
  },

  qualificationDistribution(): Promise<Array<{ name: string; value: number; color: string }>> {
    return apiRequest("/analytics/qualification-distribution")
  },

  conversionFunnel(): Promise<Array<{ stage: string; count: number; rate: string; fill: string }>> {
    return apiRequest("/analytics/conversion-funnel")
  },

  confidenceDistribution(): Promise<Array<{ range: string; count: number }>> {
    return apiRequest("/analytics/confidence-distribution")
  },

  followupPerformance(): Promise<
    Array<{ category: string; total_tasks: number; completed_rate: number; booking_rate: number }>
  > {
    return apiRequest("/analytics/followup-performance")
  },

  ownerPerformance(): Promise<
    Array<{ name: string; full_name: string; assigned_leads: number; conversion_rate: number }>
  > {
    return apiRequest("/analytics/owner-performance")
  },
}
