import { apiRequest } from "./client"
import type { AppSettings } from "@/types"

export const settingsApi = {
  get(): Promise<AppSettings> {
    return apiRequest<AppSettings>("/settings")
  },

  update(patch: Partial<AppSettings>): Promise<AppSettings> {
    return apiRequest<AppSettings>("/settings", {
      method: "PATCH",
      body: JSON.stringify(patch),
    })
  },
}
