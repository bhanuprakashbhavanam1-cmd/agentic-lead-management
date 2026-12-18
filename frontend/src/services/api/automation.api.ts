import { apiRequest } from "./client"
import type { WorkflowExecution, WorkflowNodeTelemetry, WorkflowSummary } from "@/types"

export const automationApi = {
  summary(): Promise<WorkflowSummary> {
    return apiRequest<WorkflowSummary>("/automation/summary")
  },

  executions(limit = 50): Promise<WorkflowExecution[]> {
    return apiRequest<WorkflowExecution[]>(`/automation/executions?limit=${limit}`)
  },

  nodes(): Promise<WorkflowNodeTelemetry[]> {
    return apiRequest<WorkflowNodeTelemetry[]>("/automation/nodes")
  },
}
