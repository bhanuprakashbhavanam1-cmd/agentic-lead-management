# LeadPilot AI — Backend Technical Documentation

Modular Monolith API and LangGraph agent runtime built with **FastAPI**, **SQLAlchemy 2.x**, **Alembic**, **Supabase PostgreSQL**, and **Google Gemini** (`gemini-flash-lite-latest`), running natively without Docker.

> **Related Docs:** [Root Project README](../README.md) · [Frontend Documentation](../frontend/README.md) · [API Contract](API_CONTRACT.md)

---

## Table of Contents

- [1. Backend Overview](#1-backend-overview)
- [2. Backend Technology Stack](#2-backend-technology-stack)
- [3. Backend Directory Structure](#3-backend-directory-structure)
- [4. Backend Architecture](#4-backend-architecture)
- [5. Environment Configuration](#5-environment-configuration)
- [6. Backend Installation](#6-backend-installation)
- [7. Database Architecture](#7-database-architecture)
- [8. Authentication and Authorization](#8-authentication-and-authorization)
- [9. API Documentation](#9-api-documentation)
- [10. Webhook Architecture](#10-webhook-architecture)
- [11. AI Qualification & Scheduling Pipelines](#11-ai-qualification--scheduling-pipelines)
- [12. Scoring Engine](#12-scoring-engine)
- [13. Lead Lifecycle and Status Transitions](#13-lead-lifecycle-and-status-transitions)
- [14. Follow-up, Scheduling, and Human Handover](#14-follow-up-scheduling-and-human-handover)
- [15. Error Handling and Reliability](#15-error-handling-and-reliability)
- [16. Testing](#16-testing)
- [17. Troubleshooting](#17-troubleshooting)
- [18. Current Limitations and Future Improvements](#18-current-limitations-and-future-improvements)

---

## 1. Backend Overview

The FastAPI backend owns all persistent state, security boundaries, deterministic business policies, LLM agent orchestration, and external service adapters in **LeadPilot AI**:
- Exposes versioned REST APIs (`/api/v1/*`) with Swagger OpenAPI docs (`/docs`), `X-Correlation-ID` tracing, `slowapi` rate limiting, and standardized JSON error envelopes.
- Enforces multi-tenant workspace isolation, Argon2 password hashing, JWT authentication with rotating refresh tokens, and role-based access control (`admin`, `manager`, `sales_agent`).
- Orchestrates LangGraph qualification and scheduling workflows using bounded JSON repair, deterministic fallback policies, and database-backed human approval checkpoints.
- Mediates external integrations (Google Calendar OAuth/FreeBusy/Events+Meet, SMTP/Resend email, website webhooks, Instagram webhooks) behind explicit service and adapter layers.

---

## 2. Backend Technology Stack

| Component | Package / Version (`requirements.txt`) | Role |
| --- | --- | --- |
| **Runtime** | Python 3.11+ (verified on 3.14) | Backend execution runtime |
| **Web Framework** | `fastapi>=0.115.0`, `uvicorn[standard]>=0.32.0` | ASGI API server, OpenAPI docs, `BackgroundTasks` |
| **Validation & Settings** | `pydantic>=2.10.0`, `pydantic-settings>=2.7.0`, `email-validator>=2.2.0` | Request/response DTOs, `.env` parsing, strict AI JSON validation |
| **ORM & Migrations** | `sqlalchemy>=2.0.36`, `alembic>=1.14.0`, `psycopg[binary]>=3.2.3` | SQLAlchemy 2.x models, schema migrations, Postgres driver |
| **Database** | Supabase PostgreSQL (PgBouncer `:6543` / Session `:5432`) | Managed PostgreSQL with SSL (`NullPool`, no prepared statements on pooler) |
| **Agent Orchestration** | `langgraph>=0.2.60`, `langchain-core>=0.3.28` | Stateful qualification & scheduling workflows + `interrupt()` checkpoints |
| **LLM Providers** | `langchain-google-genai>=2.0.8`, `langchain-openai>=0.2.14` | Google Gemini (`gemini-flash-lite-latest`) primary; OpenAI optional |
| **Auth & Encryption** | `pyjwt>=2.10.0`, `argon2-cffi>=23.1.0`, `cryptography` (Fernet) | HS256 JWT tokens, Argon2 password hashes, encrypted Google tokens |
| **HTTP & Security** | `httpx>=0.28.1`, `slowapi>=0.1.9`, `python-multipart>=0.0.19` | External API client (Google Calendar / Resend) and IP rate limiting |
| **Optional Queue** | `redis>=5.2.0`, `celery>=5.4.0` | Optional distributed workers (`REDIS_URL` blank runs without Redis) |
| **Testing** | `pytest>=8.3.4`, `pytest-asyncio>=0.25.0` | Unit, integration, and ASGI contract test runner |

---

## 3. Backend Directory Structure

```text
backend/
├── .env.example                           # Environment template without secrets
├── API_CONTRACT.md                        # Concise API contract reference
├── README.md                              # This document
├── alembic.ini                            # Alembic migration settings
├── requirements.txt                       # Python dependencies
├── alembic/
│   ├── env.py                             # SQLAlchemy metadata binding for migrations
│   └── versions/
│       ├── 0001_initial_schema.py         # Core 15 tables
│       └── 0002_scheduling_and_notifications.py  # Scheduling, notifications & checkpoints
├── app/
│   ├── main.py                            # App factory, CORS, correlation/security middleware, /health
│   ├── agents/
│   │   ├── checkpointer.py                # SQLAlchemy-backed DatabaseCheckpointSaver
│   │   ├── graph.py                       # LangGraph qualification graph builder & provider selector
│   │   ├── scheduling_graph.py            # LangGraph scheduling graph with interrupt() gates
│   │   ├── state.py                       # QualificationGraphState TypedDict
│   │   ├── nodes/                         # extract.py, qualify.py, score.py, route.py, human_review.py
│   │   ├── prompts/                       # qualification_prompts.py, scheduling_prompts.py
│   │   ├── providers/                     # base.py, gemini_provider.py, openai_provider.py
│   │   └── validators/                    # qualification_validator.py (Pydantic parser + fallback)
│   ├── api/
│   │   ├── router.py                      # Aggregates /api/v1 routers
│   │   └── v1/                            # activity, analytics, appointments, approvals, auth,
│   │                                      # automation, conversations, followups, integrations,
│   │                                      # leads, messages, notifications, settings, team, users, webhooks
│   ├── core/
│   │   ├── config.py                      # Settings & Supabase URL/SSL normalization
│   │   ├── dependencies.py                # get_current_user, require_roles RBAC dependencies
│   │   ├── exceptions.py                  # Standardized AppException & validation handlers
│   │   ├── logging.py                     # JSON/structured correlation_id_ctx logging
│   │   └── security.py                    # Argon2, JWT issue/decode, token SHA256, Fernet encryption
│   ├── database/
│   │   ├── base.py                        # UUIDPrimaryKeyMixin, TimestampMixin, JSONType, Base
│   │   └── session.py                     # Engine config (NullPool/SSL for Supabase) & SessionLocal
│   ├── domain/
│   │   ├── enums/__init__.py              # LeadStatus, ApprovalType, AppointmentStatus, NotificationType, etc.
│   │   └── policies/status_policy.py      # ALLOWED_STATUS_TRANSITIONS state machine
│   ├── integrations/
│   │   ├── base.py                        # AdapterDispatchResult
│   │   ├── calendar/adapter.py            # GoogleCalendarAdapter (OAuth, FreeBusy, Events+Meet)
│   │   ├── email/adapter.py               # EmailAdapter (SMTP & Resend)
│   │   ├── instagram/adapter.py           # InstagramAdapter (challenge & HMAC verify; DM stub)
│   │   ├── teams/adapter.py               # MicrosoftTeamsAdapter (webhook alert adapter)
│   │   └── website/adapter.py             # WebsiteWebhookPayload normalizer
│   ├── models/                            # SQLAlchemy ORM models (user, lead, conversation, message,
│   │                                      # approval, appointment, notification, checkpoint, activity,
│   │                                      # audit, integration, outbox, workflow)
│   ├── repositories/                      # Workspace-scoped queries (user, lead, conversation, approval, activity)
│   ├── schemas/                           # Pydantic v2 schemas (auth, common, lead, conversation, approval,
│   │                                      # activity, scheduling, settings)
│   ├── services/                          # Business orchestration services + scheduling_rules.py
│   ├── utils/                             # idempotency.py, pagination.py, validators.py
│   └── workers/                           # Optional Celery tasks (celery_app, lead_tasks, outbox_tasks, followup_tasks)
├── scripts/
│   └── seed_admin.py                      # Optional CLI bootstrap script
├── tests/                                 # Pytest suite (api/, integration/, unit/, conftest.py)
└── test_*.py                              # Standalone ad-hoc verification scripts
```

---

## 4. Backend Architecture

Requests pass sequentially through FastAPI middleware (`slowapi` rate limiter, CORS, `X-Correlation-ID` + security headers), JWT/RBAC route dependencies, Pydantic schema validation, application services, repositories, and database commits:

```mermaid
flowchart LR
    Req["HTTP Request"] --> MW["Middleware Layer\n(CORS, slowapi, X-Correlation-ID, Security Headers)"]
    MW --> Router["API v1 Router (/api/v1/*)\nPydantic Request Validation"]
    Router --> Deps["Auth & RBAC Dependencies\n(get_current_user / require_roles)"]
    Deps --> Service["Application Services\n(Lead, Qualification, Scoring, Routing,\nAppointment, GoogleCalendar, Approval)"]
    Service --> Policy["Domain Policies\n(status_policy, scheduling_rules)"]
    Service --> Agent["LangGraph Workflows\n(graph.py / scheduling_graph.py)"]
    Service --> Adapter["Integration Adapters\n(Google Calendar, Email, Instagram, Website)"]
    Service --> Repo["Workspace-Scoped Repositories"]
    Repo --> DB[("Supabase PostgreSQL\nvia SQLAlchemy Session")]
```

---

## 5. Environment Configuration

Copy `backend/.env.example` to `backend/.env` and replace placeholders with local values. Never commit `.env` or real secrets.

```env
APP_ENV=development
APP_NAME=LeadPilot AI API
APP_SECRET_KEY=change-me-to-a-strong-32-plus-char-secret-key

DATABASE_URL=postgresql+psycopg://postgres.YOUR_PROJECT_REF:YOUR_DB_PASSWORD@aws-0-us-east-1.pooler.supabase.com:6543/postgres?sslmode=require
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=

# Leave blank to run without Redis/Celery
REDIS_URL=

JWT_SECRET_KEY=change-me-to-a-strong-jwt-signing-secret-key
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
JWT_REFRESH_TOKEN_EXPIRE_DAYS=14

AI_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-flash-lite-latest
GEMINI_PROJECT_ID=

OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini

INSTAGRAM_APP_ID=
INSTAGRAM_APP_SECRET=
INSTAGRAM_VERIFY_TOKEN=
INSTAGRAM_ACCESS_TOKEN=

WEBSITE_WEBHOOK_SECRET=dev-website-webhook-secret

GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/integrations/google-calendar/callback
GOOGLE_TOKEN_ENCRYPTION_KEY=

EMAIL_PROVIDER=none
EMAIL_FROM_ADDRESS=
EMAIL_FROM_NAME=LeadPilot AI
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_USE_TLS=true
RESEND_API_KEY=

MICROSOFT_CLIENT_ID=
MICROSOFT_CLIENT_SECRET=

FRONTEND_ORIGIN=http://localhost:5173
ALLOW_INITIAL_ADMIN_REGISTER=true
RATE_LIMIT_PER_MINUTE=120
```

Notes from [`app/core/config.py`](app/core/config.py):
- `DATABASE_URL` normalizes `postgres://` and `postgresql://` prefixes to `postgresql+psycopg://` and injects `sslmode=require` automatically for `supabase.co`/`supabase.com` hosts.
- When connecting via Supabase Transaction Pooler (`:6543` / `pooler.supabase.com`), [`app/database/session.py`](app/database/session.py) selects `NullPool` and disables server-side prepared statements (`prepare_threshold=None`).

---

## 6. Backend Installation

### Windows PowerShell (Native, No Docker)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env with Supabase DATABASE_URL, secrets, and GEMINI_API_KEY
.\.venv\Scripts\python.exe -m alembic upgrade head
# Optional bootstrap (creates initial workspace, Alex Rivera admin & 3 sample leads if users=0)
.\.venv\Scripts\python.exe -m scripts.seed_admin
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Linux / macOS
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## 7. Database Architecture

Schema migrations live in `alembic/versions/` (`0001_initial_schema` -> `0002_scheduling`).

- **Workspace Isolation**: Every business model (`users`, `leads`, `conversations`, `messages`, `approvals`, `appointments`, `appointment_slots`, `notifications`, `workflow_executions`, `activities`, `audit_logs`, `integrations`, `workspace_settings`, `follow_up_tasks`, `outbox_events`) carries `workspace_id` referencing `workspaces.id` (`CASCADE`). Repository lookups always filter by `current_user.workspace_id`.
- **Auth & Sessions**: `users` stores Argon2 password hashes and `UserRole`; `refresh_tokens` stores SHA-256 token hashes (`token_hash`), expiration timestamps, and revocation flags for rotation.
- **Core CRM & Scheduling**: `leads` tracks normalized identity (`normalized_email`, `normalized_phone`), AI attributes, score, confidence, `status`, and `opted_out`; `appointments` links `lead_id`, `conversation_id`, `calendar_integration_id`, `booking_approval_id`, `email_approval_id`, `confirmation_message_id`, and `rescheduled_from_id` (`uq_appointment_workspace_idempotency`); `appointment_slots` stores proposed slots with expiry.
- **Observability & Reliability**: `webhook_events` guarantees idempotency via unique `(provider, external_event_id)`; `outbox_events` buffers external notifications/dispatch requests with retry counts; `langgraph_checkpoints` and `langgraph_checkpoint_writes` persist stateful graph progress across process restarts.

```mermaid
erDiagram
    workspaces ||--o{ users : "contains"
    users ||--o{ refresh_tokens : "issues"
    workspaces ||--o{ leads : "owns"
    leads ||--o{ lead_notes : "notes"
    leads ||--o{ conversations : "threads"
    conversations ||--o{ messages : "stores"
    leads ||--o{ workflow_executions : "traces"
    leads ||--o{ approvals : "gates"
    leads ||--o{ appointments : "schedules"
    appointments ||--o{ appointment_slots : "offers"
    appointments ||--o{ notifications : "alerts"
    leads ||--o{ follow_up_tasks : "assigns"
    leads ||--o{ activities : "records"
    workspaces ||--o{ audit_logs : "audits"
    workspaces ||--o{ integrations : "encrypts"
    workspaces ||--|| workspace_settings : "configures"
    workspaces ||--o{ webhook_events : "dedupes"
    workspaces ||--o{ outbox_events : "queues"
```

---

## 8. Authentication and Authorization

Implemented in [`app/api/v1/auth.py`](app/api/v1/auth.py), [`app/core/security.py`](app/core/security.py), and [`app/core/dependencies.py`](app/core/dependencies.py):

- **Registration (`POST /api/v1/auth/register`)**: When `users` count is `0`, creates the workspace (`Workspace` + default `WorkspaceSettings` + unconfigured `Integration` rows) and assigns `UserRole.ADMIN`. Subsequent open registrations are blocked (`403`) unless `ALLOW_INITIAL_ADMIN_REGISTER=true` (when enabled, new users join the default workspace with `UserRole.SALES_AGENT`).
- **Login (`POST /api/v1/auth/login`)**: Verifies Argon2 hash and active status, then issues a signed JWT `access_token` (`type="access"`, default 30 min) and stores a SHA-256 hashed `refresh_token` in `refresh_tokens` (default 14 days).
- **Token Rotation (`POST /api/v1/auth/refresh`)**: Validates JWT signature and `type == "refresh"`, verifies the token hash is non-revoked and unexpired in `refresh_tokens`, marks the previous token revoked (`revoked=True`), and issues a new token pair.
- **Logout (`POST /api/v1/auth/logout`)**: Revokes either the provided `refresh_token` or all active refresh tokens belonging to the authenticated user.
- **Protected Routes & RBAC**:
  - `get_current_user` extracts the bearer JWT and verifies active user membership.
  - `sales_agent` users are scoped strictly to leads/conversations/appointments owned by or assigned to them (`ForbiddenException` on cross-agent access).
  - `require_roles(UserRole.ADMIN, UserRole.MANAGER)` gates destructive or external approval actions (`DELETE /leads/{id}`, `POST /leads/{id}/assign`, `POST /approvals/{id}/approve|reject|needs-info|edit|assign|regenerate`, `POST /messages/{id}/approve-and-send`, `POST /appointments/{id}/select-slot|cancel`, `GET /integrations/google-calendar/connect`, `POST /integrations/google-calendar/select-calendar`, `DELETE /integrations/google-calendar/disconnect`, `PATCH /settings`, and team mutations).

---

## 9. API Documentation

Base prefix: `/api/v1` (except `GET /health`). All errors use a uniform JSON structure:
```json
{
  "error": {
    "code": "string",
    "message": "string",
    "details": {},
    "correlation_id": "uuid"
  }
}
```

### Core Endpoint Summary

| Group | Method & Path | Purpose | Auth | Request / Key Response Fields |
| --- | --- | --- | --- | --- |
| **Health** | `GET /health` | DB (`SELECT 1`) & Redis check | Public | `HealthResponse` (`status`, `database`, `redis`, `ai_provider`) |
| **Auth** | `POST /auth/register`, `/login`, `/refresh`, `/logout`, `GET/PATCH /auth/me` | Session lifecycle & user profile | Public (`/register`, `/login`, `/refresh`) / Bearer | `RegisterRequest`, `LoginRequest`, `RefreshRequest` -> `TokenResponse` / `UserOut` |
| **Leads** | `POST /leads` | Create lead + duplicate check + trigger qualification | Bearer | `LeadCreate` (`name`, `requirement`, `source`, `email`, `budget`, `timeline`, `run_qualification_async`) -> `201 LeadCreateResponse` |
| **Leads** | `GET /leads`, `GET/PATCH/DELETE /leads/{lead_id}` | Paginated query, update commercial fields, delete | Bearer (`DELETE`: Admin/Mgr) | `PaginatedResponse[LeadOut]` / `LeadUpdate` -> `LeadOut` |
| **Leads** | `POST /leads/{lead_id}/qualify`, `/score`, `/assign`, `/change-status` | Re-run LangGraph, score, assign owner, change status | Bearer (`assign`: Admin/Mgr) | `LeadQualifyRequest`, `LeadAssignRequest`, `LeadStatusChangeRequest` -> `LeadOut` (`422` invalid transition) |
| **Conversations** | `GET /conversations`, `GET/POST /{id}/messages`, `POST /{id}/draft`, `POST /{id}/customer-reply` | Thread listing, human reply (`opted_out` checked), AI draft, customer reply scheduling hook | Bearer | `MessageCreate`, `DraftGenerateRequest`, `CustomerReplyInput` -> `MessageOut` (`403 contact_opted_out` if opted out) |
| **Messages** | `POST /messages/{message_id}/approve-and-send` | Approve draft & send email via `EmailAdapter` | Admin/Manager | `EmailApproveAndSendRequest` -> `MessageOut` |
| **Approvals** | `GET /approvals`, `POST /approvals/{id}/approve`, `/reject`, `/needs-info`, `/edit`, `/assign`, `/regenerate` | List queue & decide (`appointment_booking`, `email_send`, qualification gates) | Admin/Manager for mutations | `ApprovalDecisionRequest` (`selected_slot_id`, `edited_subject`, `edited_response`, `decision_reason`) -> `ApprovalOut` |
| **Appointments** | `POST /appointments`, `GET /appointments`, `/availability`, `POST /{id}/search-slots`, `/select-slot`, `/reschedule`, `/cancel`, `/reconcile-meet` | Manual/API scheduling, FreeBusy slot lookup, slot selection, reschedule, cancel, Meet sync | Bearer (`select-slot`, `cancel`: Admin/Mgr) | `AppointmentCreateRequest`, `SearchSlotsRequest`, `SelectSlotRequest`, `RescheduleAppointmentRequest`, `CancelAppointmentRequest` -> `AppointmentOut` |
| **Google Calendar** | `GET /integrations/google-calendar/connect`, `/callback`, `/status`, `/calendars`, `POST /select-calendar`, `DELETE /disconnect` | Google OAuth flow, calendar listing/selection, disconnect | Admin/Manager (`callback` public via signed `state`; `status`/`calendars` Bearer) | `GoogleCalendarConnectResponse`, `GoogleCalendarStatusOut`, `GoogleCalendarInfo` |
| **Notifications** | `GET /notifications`, `PATCH /{id}/read`, `PATCH /read-all` | List user/role alerts & mark read | Bearer | `NotificationListOut` (`items`, `unread_count`) |
| **Webhooks** | `POST /webhooks/website`, `GET/POST /webhooks/instagram`, `POST /webhooks/inbound-message` | Website lead ingestion, IG challenge/HMAC events, follow-up reply ingestion | `X-Website-Secret` / Meta `X-Hub-Signature-256` | `WebsiteWebhookPayload`, `InstagramWebhookPayload`, `InboundMessageWebhookPayload` -> `202` (`401`/`503` on missing/invalid secret) |
| **Workspace** | `GET/POST /followups`, `/overdue`, `/{id}/complete`, `GET /automation/*`, `GET /analytics/*`, `GET /activity`, `GET /audit-logs`, `GET/PATCH /settings`, `GET/POST/PATCH /team` | Follow-up queue, pipeline telemetry, analytics KPIs, logs, workspace settings & team RBAC | Bearer (`PATCH /settings` & `/team` write: Admin/Mgr) | `WorkspaceSettingsUpdate`, `FollowUpCreateRequest`, `TeamMemberOut` |

---

## 10. Webhook Architecture

Implemented in [`app/api/v1/webhooks.py`](app/api/v1/webhooks.py) and [`app/services/ingestion_service.py`](app/services/ingestion_service.py):

1. **Website Webhook (`POST /api/v1/webhooks/website`)**:
   - Validates `X-Website-Secret` header against `WEBSITE_WEBHOOK_SECRET` (`503` if unconfigured, `401` if mismatched).
   - Derives `event_id` from `payload.event_id` or SHA-256 of canonical JSON payload, records `(provider="website", external_event_id)` via `record_webhook_event_if_new()`, normalizes payload (`normalize_website_payload`), creates/deduplicates the lead, and runs `QualificationService.qualify_lead()`.
2. **Instagram Webhook (`GET` & `POST /api/v1/webhooks/instagram`)**:
   - `GET`: Verifies `hub.mode == "subscribe"` and `hub.verify_token == INSTAGRAM_VERIFY_TOKEN`, returning plain-text `hub.challenge` (`403` otherwise).
   - `POST`: Requires `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, and `INSTAGRAM_VERIFY_TOKEN` (`503` otherwise), validates `X-Hub-Signature-256` HMAC-SHA256 signature over raw request bytes (`401` if invalid), ignores `is_echo` messages, normalizes DM events, and either appends to an existing `external_conversation_id` (`ig-conv-<sender_id>`) -> triggering `SchedulingWorkflowService` — or creates & qualifies a new lead.
   - **Live Status**: Inbound signature verification and payload parsing are fully implemented; outbound `InstagramAdapter.send_direct_message()` is **not** wired to Meta's Graph Send API (`status="queued_unverified"`, `dispatched=False`).
3. **Inbound Follow-Up Webhook (`POST /api/v1/webhooks/inbound-message`)**:
   - Routes customer replies (`website`, `website_chat`, `email`, `instagram`) idempotently into existing conversations and invokes `SchedulingWorkflowService.process_customer_message()`.

---

## 11. AI Qualification & Scheduling Pipelines

### A. Qualification Graph (`app/agents/graph.py`)
```mermaid
flowchart TD
    START([START]) --> N1["normalize_input — Strip control chars, set prompt_version"]
    N1 --> N2["extract_information — Gemini or OpenAI structured JSON"]
    N2 --> N3["validate_output — Pydantic parse, max 1 repair, safe fallback"]
    N3 --> N4["score_lead — Deterministic 70/30 blend and policy flags"]
    N4 -->|human_review| N5[human_review_route]
    N4 -->|hot| N6[hot_route]
    N4 -->|warm| N7[warm_route]
    N4 -->|cold| N8[cold_route]
    N5 --> END([END])
    N6 --> END
    N7 --> END
    N8 --> END
```

- **Repair & Safe Fallback ([`app/agents/nodes/qualify.py`](app/agents/nodes/qualify.py))**: If initial JSON fails `AIQualificationStructured.model_validate()`, performs at most `1` bounded repair call (`repairs < 1`). If repair fails or provider is unconfigured/unavailable, `build_safe_fallback_qualification()` returns `category="warm"`, `score=60`, `confidence=0.62`, and forces `human_review_required=True`.

### B. Scheduling Graph (`app/agents/scheduling_graph.py`)
- Uses persistent database checkpointing (`DatabaseCheckpointSaver` in `langgraph_checkpoints` / `langgraph_checkpoint_writes`) keyed by `appt-{appointment.id}`.
- Stages: `receive_customer_message` -> `detect_scheduling_intent` -> `extract_appointment_details` (`AppointmentRequest`) -> `validate_extracted_details` -> either `generate_clarification` (saving `ai_draft` without auto-sending) or `check_calendar_availability` -> `calculate_available_slots` -> `create_booking_approval` -> `interrupt("waiting_booking_approval")` -> post-booking resume (`recheck_calendar_availability` -> Google Event + Meet -> `generate_confirmation_email` -> `interrupt("waiting_email_approval")` -> `send_confirmation_email`).

---

## 12. Scoring Engine

[`app/services/scoring_service.py`](app/services/scoring_service.py) (`SCORING_RULE_VERSION = "rules-v1.0"`):
- **Configurable Weights (`workspace_settings.settings_json["scoring"]`)**: `budgetWeight` (`30`), `urgencyWeight` (`25`), `buyingIntentWeight` (`25`), `decisionMakerWeight` (`12`), `businessFitWeight` (`8`).
- **Rule Ratio Evaluation**: Regex budget matching (`>= $25k` -> `1.0`, `$10k–$24k` -> `0.72`), urgency keywords (`asap`, `this month`, `2 weeks`, `30 days` -> `1.0`), technical intent keyword hits (`portal`, `mvp`, `integration`, `migration`, `automation`, `api`, `dashboard`, `app`, `platform`, `security`, `redesign`, `ai`), `decision_maker` flag, and named-company check.
- **Final Score Blend**: `round(0.70 * rule_score + 0.30 * ai_output.score)` clamped to `0..100`.
- **Categories**: `>=75` -> `hot`, `52–74` -> `warm`, `<52` -> `cold`.
- **Recommended Action & Review**: Sets `human_review_required=True` and `approval_type` (`human_requested`, `complaint`, `sensitive_request`, `low_confidence` below `confidenceThreshold` default `75%`, or `action_approval`).

---

## 13. Lead Lifecycle and Status Transitions

Enforced deterministically by `validate_status_transition()` in [`app/domain/policies/status_policy.py`](app/domain/policies/status_policy.py). Any disallowed transition raises `422 Unprocessable Entity` (`code="invalid_status_transition"`).

```mermaid
stateDiagram-v2
    [*] --> New
    New --> AI_Qualified: "AI Qualified"
    New --> Pending_Approval: "Pending Approval"
    New --> Nurture: "Nurture"
    New --> Archived: "Archived"

    AI_Qualified --> Pending_Approval: "Pending Approval"
    AI_Qualified --> Followup_Scheduled: "Follow-up Scheduled"
    AI_Qualified --> Meeting_Booked: "Meeting Booked"
    AI_Qualified --> Nurture: "Nurture"
    AI_Qualified --> Converted: "Converted"
    AI_Qualified --> Archived: "Archived"

    Pending_Approval --> AI_Qualified: "AI Qualified"
    Pending_Approval --> Followup_Scheduled: "Follow-up Scheduled"
    Pending_Approval --> Meeting_Booked: "Meeting Booked"
    Pending_Approval --> Nurture: "Nurture"
    Pending_Approval --> Archived: "Archived"

    Followup_Scheduled --> Meeting_Booked: "Meeting Booked"
    Followup_Scheduled --> Pending_Approval: "Pending Approval"
    Followup_Scheduled --> Converted: "Converted"
    Followup_Scheduled --> Nurture: "Nurture"
    Followup_Scheduled --> Archived: "Archived"

    Meeting_Booked --> Converted: "Converted"
    Meeting_Booked --> Followup_Scheduled: "Follow-up Scheduled"
    Meeting_Booked --> Nurture: "Nurture"
    Meeting_Booked --> Archived: "Archived"

    Nurture --> AI_Qualified: "AI Qualified"
    Nurture --> Followup_Scheduled: "Follow-up Scheduled"
    Nurture --> Meeting_Booked: "Meeting Booked"
    Nurture --> Converted: "Converted"
    Nurture --> Archived: "Archived"

    Converted --> Archived: "Archived"
    Archived --> New: "New"
    Archived --> Nurture: "Nurture"
```

*(Note: Enum string values stored in DB use spaces/hyphens as defined in `LeadStatus`, e.g., `"AI Qualified"`, `"Pending Approval"`, `"Follow-up Scheduled"`, `"Meeting Booked"`.)*

---

## 14. Follow-up, Scheduling, and Human Handover

- **AI Drafts vs. Sent Messages**: `POST /conversations/{id}/draft` and scheduling clarification nodes create `Message` records with `sender_type="ai_draft"` and `delivery_status="draft"`. They are **never** treated as sent messages. `ConversationService.send_message()` requires explicit human submission and checks `lead.opted_out == False`.
- **Proposed Slots vs. Booked Meetings**: `AppointmentService.search_and_propose_slots()` saves `AppointmentSlot` rows with `availability_status="available"` and creates an `appointment_booking` approval (`expires_at` = 24 hours). Selecting a slot marks only `selected=True` on the slot. Only after an `admin` or `manager` approves (`POST /approvals/{id}/approve`) does `approve_and_book()` recheck FreeBusy live, create the Google Calendar event + Google Meet link, persist `calendar_event_id` and `meeting_url`, and mark `status="booked"` (or `"meeting_link_pending"` if Google Meet URI is delayed).
- **Confirmation Email Approval**: Immediately after booking, `prepare_confirmation_email()` creates a draft message referencing the real date, time, timezone, and Meet URL, plus a second `email_send` approval. `EmailAdapter` dispatches only upon `admin`/`manager` approval (`approve` or `POST /messages/{id}/approve-and-send`). Permanent email failure creates a manual `FollowUpTask` and team `Notification`.
- **Human Takeover**: Triggered automatically for complaints, explicit human requests, low confidence, or sensitive keywords (`ApprovalType` queue), pausing automated scheduling/sending until reviewed.

---

## 15. Error Handling and Reliability

| Failure Mode | Implemented Handling |
| --- | --- |
| **LLM Error / Provider Unconfigured** | Qualification falls back to `build_safe_fallback_qualification()` (`human_review_required=True`); scheduling falls back to `_heuristic_extract()`. |
| **Invalid LLM JSON Output** | Qualification runs 1 bounded JSON repair prompt; scheduling runs deterministic regex extraction on failure. |
| **Webhook Replay** | `webhook_events` enforces `UNIQUE (provider, external_event_id)` and returns `{"status": "duplicate_ignored"}`. |
| **Database Errors & Transaction Atomicity** | Endpoint services commit at router boundaries and rollback on exceptions; SQLite in-memory testing verifies transactional integrity. |
| **Google Calendar API Errors / Retries** | `GoogleCalendarAdapter` performs exponential backoff with jitter on `429`/`5xx`/timeouts, detects FreeBusy `errors` buckets (never treating errors as free time), refreshes expired tokens automatically, and sets `requires_reauth` on revoked refresh tokens. |
| **Booking Race Conditions / Double Approval** | `approve_and_book()` checks expiration, internal slot collisions, live FreeBusy availability, and `booking_request_id` idempotency (`status="booked"` check). |
| **Outbox & Dead-Letter Queue** | `OutboxEvent` rows transition `pending -> processed` or `retry` (up to `MAX_OUTBOX_RETRIES = 5`) -> `dead_letter` inside `workers/outbox_tasks.py`. **Unverified without Celery**: automated periodic outbox draining requires running a Celery worker with `REDIS_URL`. |

---

## 16. Testing

Run the full automated suite (in-memory SQLite + mocked HTTP/LLM providers):

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Verified Test Coverage (`22 passed in 15.80s`)

| Test File | Coverage |
| --- | --- |
| [`tests/api/test_api_contracts.py`](tests/api/test_api_contracts.py) | Registration, login, refresh token rotation, RBAC (`sales_agent` vs `admin`), lead CRUD, opt-out delivery blocking (`403`), analytics aggregations, website webhook `X-Website-Secret` validation |
| [`tests/integration/test_ingestion_and_outbox.py`](tests/integration/test_ingestion_and_outbox.py) | Website webhook idempotency replay protection, outbox event dispatch/retry/dead-letter lifecycle, approval decision updating lead status & audit logs |
| [`tests/integration/test_appointment_workflow.py`](tests/integration/test_appointment_workflow.py) | End-to-end clarification -> FreeBusy -> slot approval -> booking -> Meet URL -> email approval -> send; stale slot conflict rejection, expired approval check, reschedule & cancel; mocked `GoogleCalendarAdapter` partial errors & token refresh; mocked `EmailAdapter` Resend & validation |
| [`tests/unit/test_ai_workflow.py`](tests/unit/test_ai_workflow.py) | LangGraph hot qualification, bounded JSON repair, provider failure safe fallback, Gemini content-block normalization, Supabase URL/SSL config normalization |
| [`tests/unit/test_domain_rules.py`](tests/unit/test_domain_rules.py) | Lead status transition rules, deterministic scoring weights, low-confidence & complaint review flags, email/phone normalization & HMAC verification |
| [`tests/unit/test_scheduling_rules.py`](tests/unit/test_scheduling_rules.py) | Ambiguous/past/valid relative date resolution, DST nonexistent/ambiguous times, working hours/buffer/weekend slot generation, Fernet encryption roundtrip |

*(Note: Standalone `backend/test_*.py` scripts in the backend root can also be executed individually with `.\.venv\Scripts\python.exe test_prompt_injection.py` for ad-hoc checks.)*

---

## 17. Troubleshooting

- **`psycopg.OperationalError: failed to resolve host 'db.<ref>.supabase.co'`**: Switch `DATABASE_URL` to Supabase's **Transaction Pooler** (`aws-*-pooler.supabase.com:6543`) if your local network lacks IPv6 support for direct `db.*.supabase.co` hosts.
- **`psycopg.errors.StringDataRightTruncation` on Alembic**: Alembic's default `alembic_version.version_num` column is `VARCHAR(32)`. Keep all migration `revision` IDs `<= 32` characters (already fixed in `0002_scheduling`).
- **`401 Invalid website webhook secret` in Swagger UI**: Fill in the `x-website-secret` parameter in Swagger matching `WEBSITE_WEBHOOK_SECRET` from `.env`.
- **`503 Instagram integration is not configured`**: Set `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, and `INSTAGRAM_VERIFY_TOKEN` in `.env` and restart Uvicorn.
- **`403 Invalid/Expired token` or stale settings after editing `.env`**: Restart Uvicorn so `@lru_cache` on `get_settings()` refreshes.

---

## 18. Current Limitations and Future Improvements

- **External Config Dependencies**: Live Google Calendar OAuth/Events and live SMTP/Resend email delivery require user-supplied credentials in `backend/.env` before manual end-to-end verification against Google/SMTP servers.
- **Instagram Outbound DMs**: Implement HTTP POST calls to Meta's Graph Send API inside `InstagramAdapter.send_direct_message()`.
- **Async Worker Without Redis**: Add an in-process background runner or scheduled endpoint to drain `outbox_events` and sync calendar cancellations (`reconcile-meet`) without needing Celery.
- **Webhook Workspace Routing**: `IngestionService` currently resolves the default workspace (`get_default_workspace()`); true multi-workspace webhooks will require per-workspace webhook identifiers/secrets.
