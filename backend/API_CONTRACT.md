# LeadPilot AI — Frontend/Backend API Contract (`/api/v1`)

All endpoints return JSON. Protected endpoints require `Authorization: Bearer <access_token>`.

## Authentication
- `POST /api/v1/auth/register` — Initial workspace + admin registration (or new user when enabled). Returns `TokenResponse`.
- `POST /api/v1/auth/login` — Verifies Argon2 password hash; returns `access_token`, `refresh_token`, `user`.
- `POST /api/v1/auth/refresh` — Rotates `refresh_token` (revokes previous token) and returns new `TokenResponse`.
- `POST /api/v1/auth/logout` — Revokes refresh token(s).
- `GET /api/v1/auth/me` — Returns current `UserOut`.

## Leads
- `GET /api/v1/leads` — Paginated leads (`search`, `source`, `category`, `status`, `owner_id`, `days`, `sort_by`, `sort_dir`, `page`, `page_size`).
- `POST /api/v1/leads` — Creates lead, checks deduplication matches, triggers LangGraph qualification (`run_qualification_async`).
- `GET /api/v1/leads/{lead_id}` — Detailed lead with `notes`.
- `PATCH /api/v1/leads/{lead_id}` — Updates editable commercial/contact/opt-out fields (protected AI/audit fields excluded).
- `DELETE /api/v1/leads/{lead_id}` — Admin/Manager only.
- `POST /api/v1/leads/{lead_id}/qualify` & `/score` — Re-runs LangGraph + deterministic scoring.
- `POST /api/v1/leads/{lead_id}/assign` — Admin/Manager assigns `owner_id`.
- `POST /api/v1/leads/{lead_id}/change-status` — Enforces `ALLOWED_STATUS_TRANSITIONS`.
- `GET /api/v1/leads/{lead_id}/activities`, `GET /api/v1/leads/{lead_id}/conversations`, `/notes` CRUD.

## Conversations & Approvals
- `GET /api/v1/conversations`, `GET /api/v1/conversations/{id}`, `GET /api/v1/conversations/{id}/messages`
- `POST /api/v1/conversations/{id}/messages` — Enforces `opted_out == false`.
- `POST /api/v1/conversations/{id}/draft` — Generates AI draft message (`sender_type="ai_draft"`).
- `GET /api/v1/approvals`, `POST /api/v1/approvals/{id}/approve`, `/reject`, `/needs-info`, `/edit`, `/assign` (Admin/Manager).

## Analytics, Automation, Activity, Team, Settings & Webhooks
- `GET /api/v1/analytics/*`: `overview`, `leads-over-time`, `source-performance`, `qualification-distribution`, `conversion-funnel`, `confidence-distribution`, `followup-performance`, `owner-performance`.
- `GET /api/v1/automation/summary`, `/executions`, `/nodes`.
- `GET /api/v1/activity`, `GET /api/v1/audit-logs`.
- `GET/POST/PATCH /api/v1/team`, `GET/PATCH /api/v1/settings`, `GET/POST /api/v1/followups`.
- `POST /api/v1/webhooks/website` (`X-Website-Secret`), `GET/POST /api/v1/webhooks/instagram` (Meta challenge & `X-Hub-Signature-256`).

## Standard Error Format
```json
{
  "error": {
    "code": "invalid_status_transition",
    "message": "Invalid lead status transition...",
    "details": {},
    "correlation_id": "uuid"
  }
}
```
