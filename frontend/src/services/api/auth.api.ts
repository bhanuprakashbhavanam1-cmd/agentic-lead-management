import { apiRequest } from "./client"
import type { AuthUser, TokenResponse } from "@/types"

export const authApi = {
  login(email: string, password: string): Promise<TokenResponse> {
    return apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      skipAuth: true,
      body: JSON.stringify({ email, password }),
    })
  },

  register(payload: {
    full_name: string
    email: string
    password: string
    workspace_name?: string
  }): Promise<TokenResponse> {
    return apiRequest<TokenResponse>("/auth/register", {
      method: "POST",
      skipAuth: true,
      body: JSON.stringify(payload),
    })
  },

  logout(refreshToken: string | null): Promise<{ message: string }> {
    return apiRequest("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    })
  },

  me(): Promise<AuthUser> {
    return apiRequest<AuthUser>("/auth/me")
  },
}
