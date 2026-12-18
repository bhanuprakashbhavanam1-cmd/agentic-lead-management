import { useAuthStore } from "@/stores/authStore"
import type { TokenResponse } from "@/types"

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1"

export class ApiError extends Error {
  status: number
  code: string
  details?: Record<string, unknown>

  constructor(
    message: string,
    status: number,
    code = "api_error",
    details?: Record<string, unknown>
  ) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

let refreshPromise: Promise<string | null> | null = null

async function attemptTokenRefresh(): Promise<string | null> {
  const { refreshToken, setSession, clearSession } = useAuthStore.getState()
  if (!refreshToken) {
    clearSession()
    return null
  }

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        })
        if (!res.ok) {
          clearSession()
          return null
        }
        const data = (await res.json()) as TokenResponse
        setSession(data)
        return data.access_token
      } catch {
        clearSession()
        return null
      } finally {
        refreshPromise = null
      }
    })()
  }
  return refreshPromise
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth = false, headers, ...rest } = options
  const token = useAuthStore.getState().accessToken

  const requestHeaders = new Headers(headers)
  if (!requestHeaders.has("Content-Type") && rest.body && !(rest.body instanceof FormData)) {
    requestHeaders.set("Content-Type", "application/json")
  }
  if (!skipAuth && token) {
    requestHeaders.set("Authorization", `Bearer ${token}`)
  }

  let res = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: requestHeaders,
  })

  if (res.status === 401 && !skipAuth) {
    const latestToken = useAuthStore.getState().accessToken
    const newAccessToken =
      latestToken && latestToken !== token
        ? latestToken
        : await attemptTokenRefresh()
    if (newAccessToken) {
      requestHeaders.set("Authorization", `Bearer ${newAccessToken}`)
      res = await fetch(`${API_BASE_URL}${path}`, {
        ...rest,
        headers: requestHeaders,
      })
    }
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`
    let code = "api_error"
    let details: Record<string, unknown> | undefined
    try {
      const errBody = await res.json()
      if (errBody?.error) {
        message = errBody.error.message ?? message
        code = errBody.error.code ?? code
        details = errBody.error.details
        const fieldErrors = details?.errors
        if (code === "validation_error" && Array.isArray(fieldErrors) && fieldErrors.length > 0) {
          const formatted = fieldErrors
            .map((e: { loc?: unknown[]; msg?: string }) => {
              const loc = Array.isArray(e.loc)
                ? e.loc.filter((part) => part !== "body").join(".")
                : ""
              return loc ? `${loc}: ${e.msg ?? "invalid"}` : (e.msg ?? "invalid")
            })
            .join("; ")
          if (formatted) {
            message = formatted
          }
        }
      } else if (errBody?.detail) {
        message = typeof errBody.detail === "string" ? errBody.detail : message
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(message, res.status, code, details)
  }

  if (res.status === 204) {
    return undefined as T
  }
  return (await res.json()) as T
}
