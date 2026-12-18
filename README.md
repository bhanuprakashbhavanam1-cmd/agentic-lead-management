# LeadPilot AI — Agentic AI Lead Management & Appointment Scheduling System

**Category:** Agentic AI / B2B Lead Management & Scheduling Automation  
**Value Proposition:** Captures multi-channel inbound B2B inquiries, qualifies and scores leads through a guarded LangGraph + deterministic rule pipeline, coordinates Google Calendar availability & Meet scheduling, and enforces human-in-the-loop approval before sensitive decisions or customer dispatches.

---

## Table of Contents

- [1. Project Overview](#1-project-overview)
- [2. Key Features](#2-key-features)
- [3. System Architecture](#3-system-architecture)
- [4. End-to-End Workflow](#4-end-to-end-workflow)
- [5. Technology Stack](#5-technology-stack)
- [6. Repository Structure](#6-repository-structure)
- [7. Installation and Setup](#7-installation-and-setup)
- [8. Environment Variables](#8-environment-variables)
- [9. Application URLs](#9-application-urls)
- [10. Database Design](#10-database-design)
- [11. API Documentation](#11-api-documentation)
- [12. AI Agent Architecture](#12-ai-agent-architecture)
- [13. Lead Scoring](#13-lead-scoring)
- [14. Security and Guardrails](#14-security-and-guardrails)
- [15. Testing](#15-testing)
- [16. Current Limitations](#16-current-limitations)
- [17. Future Improvements](#17-future-improvements)
- [18. Assessment Deliverables](#18-assessment-deliverables)
- [19. Author and Project Information](#19-author-and-project-information)

> **Component Docs:** See [Backend Documentation](backend/README.md) and [Frontend Documentation](frontend/README.md) for service internals, schemas, setup commands, and UI details.

---

## 1. Project Overview

### The Business Problem
Technology-services consultancies receive inbound leads across website contact forms, email threads, and social DMs such as Instagram. Manual triage fails for four reasons:
1. **Slow initial response**: Sales teams spend time copying scattered inquiries into spreadsheets or CRMs while high-intent buyers move on.
2. **Inconsistent qualification**: Different reps evaluate budget, timeline, urgency, and technical fit subjectively.
3. **Scheduling back-and-forth**: Checking calendar availability, respecting buffer windows/timezones, creating video links, and drafting confirmations consumes manual hours.
4. **Unsafe AI autonomy risk**: Letting an LLM book calendar slots or email customers unverified pricing/SLA commitments directly creates operational and reputational liability.

### How LeadPilot AI Solves It
LeadPilot AI combines a **FastAPI modular monolith**, **Supabase PostgreSQL**, **LangGraph** orchestration (using **Google Gemini** `gemini-flash-lite-latest` with OpenAI fallback), and a **React 19 + TypeScript** macOS-glassmorphism console:
- **What makes it agentic**: Stateful LangGraph workflows (`build_qualification_graph` and `build_scheduling_graph`) normalize untrusted customer messages, extract structured Pydantic payloads, automatically attempt bounded JSON schema repair on malformed outputs, fall back deterministically if the LLM fails, calculate calendar availability, and pause at persistent database-backed `interrupt()` gates (`DatabaseCheckpointSaver`).
- **How human intervention works**: AI never sends external emails or confirms Google Calendar bookings autonomously when human review is required. Low-confidence scores, complaints, human-agent requests, sensitive/legal keywords (`HIPAA`, `SOC2`, `NDA`, `discount`, `SLA`, custom pricing), appointment slot bookings (`appointment_booking`), and confirmation emails (`email_send`) route to the **Approval Center** (`/approvals`), where an `admin` or `manager` must explicitly approve, reject, edit, or request clarification.

---

## 2. Key Features

### Implemented & Verified in Codebase
- **Multi-Source Webhook & API Lead Capture**: Website form webhook (`POST /api/v1/webhooks/website`), Instagram webhook (`GET/POST /api/v1/webhooks/instagram`), generic inbound message webhook (`POST /api/v1/webhooks/inbound-message`), and manual lead creation (`POST /api/v1/leads`).
- **Lead Normalization & Cross-Channel Duplicate Detection**: Normalizes emails/phones and flags matches across normalized email, normalized phone, and `source_external_id`.
- **Webhook Idempotency**: Unique `(provider, external_event_id)` deduplication in `webhook_events` ignores replayed webhook deliveries (`duplicate_ignored`).
- **AI Qualification with Guarded Repair & Fallback**: LangGraph qualification pipeline extracts `AIQualificationStructured`, performs one bounded JSON repair attempt on invalid output, and applies `build_safe_fallback_qualification()` when LLM output fails or no API key is set.
- **Deterministic Business Scoring + Confidence Thresholding**: `compute_deterministic_score()` blends configurable weighted rules (`70%`) with AI evidence (`30%`) into `hot` (`>=75`), `warm` (`52–74`), and `cold` (`<52`) tiers, enforcing human review below workspace `confidenceThreshold` (default `75%`).
- **Stateful Scheduling & Google Calendar Integration**: LangGraph scheduling graph backed by `langgraph_checkpoints` / `langgraph_checkpoint_writes`, deterministic date/DST/buffer/working-hour slot calculation (`scheduling_rules.py`), encrypted Google OAuth credential storage, FreeBusy availability check, Google Calendar Events + Google Meet (`hangoutsMeet`) creation, reschedule, cancel, and Meet reconciliation.
- **Human-in-the-Loop Approvals & Drafts**: Approval Center handles `low_confidence`, `sensitive_request`, `complaint`, `human_requested`, `action_approval`, `appointment_booking`, and `email_send` gates. Conversations support AI reply drafting (`sender_type="ai_draft"`) without auto-sending.
- **Lead Lifecycle Policy & CRM Workspace**: Enforced status state machine (`ALLOWED_STATUS_TRANSITIONS`), persisted lead notes, multi-column Conversations Inbox, Follow-up Tasks, Notifications (`notifications` table + header bell UI), Activity Timeline, Immutable Audit Logs, Analytics charts, Team RBAC, and Workspace Settings.

### Partially Implemented / External Integration Status
- **Google Calendar OAuth & Events**: Full adapter and backend/frontend flows implemented and tested via `httpx.MockTransport`; live Google booking requires setting `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `backend/.env` and completing OAuth in **Settings**.
- **Confirmation Email Delivery**: `EmailAdapter` implements real `smtp` (`smtplib`) and `resend` (`httpx`) dispatch with opt-out checks and single-send guards, tested with mocks; live sending requires configuring `EMAIL_PROVIDER` (`smtp` or `resend`) credentials in `backend/.env` (default is `none`).
- **Instagram Outbound DM Dispatch**: Webhook challenge verification (`GET`) and HMAC-SHA256 ingestion (`POST`) are implemented; `InstagramAdapter.send_direct_message()` currently returns `queued_unverified` (`dispatched=False`) instead of calling the live Meta Graph Send API.
- **Microsoft Teams & Celery Background Workers**: `MicrosoftTeamsAdapter` (`webhooks`) and Celery tasks (`celery_app.py`, `lead_tasks.py`, `outbox_tasks.py`, `followup_tasks.py`) exist for optional Redis/Celery deployments; in the default Docker-free setup (`REDIS_URL` blank), qualification runs via FastAPI `BackgroundTasks` and outbox events stay persisted for dispatch.

---

## 3. System Architecture

LeadPilot AI runs natively without Docker as a **Modular Monolith** backend paired with a **Single Page Application** frontend:
- **Frontend (`frontend/`)**: React 19 SPA with Zustand (`authStore`, `uiStore`), TanStack Query caching, and an automatic `401` token-refresh retry wrapper (`apiRequest()`).
- **Backend (`backend/`)**: FastAPI `/api/v1/*` routers with slowapi rate limiting, correlation ID headers (`X-Correlation-ID`), Argon2 + JWT RBAC (`admin`, `manager`, `sales_agent`), domain policies, application services, and external adapters.
- **AI Orchestration**: Two LangGraph `StateGraph` pipelines — `build_qualification_graph` (in-memory `MemorySaver` per synchronous/background run) and `build_scheduling_graph` (persistent SQLAlchemy `DatabaseCheckpointSaver` supporting multi-turn `interrupt()` / `Command(resume=...)`).
- **Database**: Managed **Supabase PostgreSQL** connected over SSL (`psycopg` v3, `NullPool`, prepared statements disabled for PgBouncer transaction pooler `:6543` compatibility).

```mermaid
flowchart LR
    WebForm["Website Contact Form / Chat"] -->|POST X-Website-Secret| Webhooks["FastAPI Webhooks (/webhooks/*)"]
    IG["Instagram Webhook"] -->|GET challenge / POST X-Hub-Signature-256| Webhooks
    User["Sales / Admin User"] -->|HTTPS + JWT Bearer| Frontend["React 19 + Vite UI"]
    Frontend -->|/api/v1/*| API["FastAPI Modular Monolith"]

    Webhooks --> Ingestion["IngestionService + Idempotency"]
    API --> Auth["JWT Auth + RBAC + Rate Limiter"]
    Auth --> Services["Application Services\n(Lead, Qualification, Scoring, Routing,\nConversation, Approval, Appointment)"]

    Ingestion --> Services
    Services --> QualGraph["LangGraph: Qualification Pipeline"]
    Services --> SchedGraph["LangGraph: Scheduling Pipeline\n(DatabaseCheckpointSaver)"]

    QualGraph --> Gemini["LLM Provider\n(Gemini / OpenAI)"]
    SchedGraph --> Gemini

    Services --> Approvals["Human Approval Gate\n(Approvals Table)"]
    Approvals -->|Explicit Approve| Services

    Services --> DB[("Supabase PostgreSQL\n20 Tables")]
    Services --> GCal["Google Calendar API\n(OAuth, FreeBusy, Events + Meet)"]
    Services --> Email["EmailAdapter\n(SMTP / Resend)"]
    Services --> Outbox["Outbox / FollowUpTasks / AuditLogs"]
```

---

## 4. End-to-End Workflow

### Lead Qualification & Appointment Scheduling Lifecycle
1. **Capture**: Lead arrives via `POST /api/v1/webhooks/website`, `POST /api/v1/webhooks/instagram`, `POST /api/v1/webhooks/inbound-message`, or UI `POST /api/v1/leads`.
2. **Webhook Validation & Idempotency**: Secret header (`X-Website-Secret`) or Meta HMAC-SHA256 (`X-Hub-Signature-256`) is validated; `(provider, external_event_id)` is checked in `webhook_events`.
3. **Normalization & Duplicate Detection**: Adapter constructs `LeadCreate`; `LeadService` checks normalized email, normalized phone, and `source_external_id` to attach potential duplicate matches (or appends inbound follow-up messages to an existing `Conversation`).
4. **Persistence**: `Lead`, `Conversation`, initial customer `Message`, `WorkflowExecution`, and `Activity` are persisted atomically.
5. **AI Extraction & Validation**: LangGraph `normalize_input` sanitizes control characters, wraps input in `<UNTRUSTED_CUSTOMER_INPUT>` delimiters, calls Gemini/OpenAI for `AIQualificationStructured`, runs Pydantic validation (`validate_qualification_payload`), attempts at most 1 repair pass if invalid, and falls back to `build_safe_fallback_qualification()` on failure.
6. **Deterministic Scoring & Routing**: `compute_deterministic_score()` computes `score` (0–100) and `category` (`hot`/`warm`/`cold`). If `requests_human`, `is_complaint`, `contains_sensitive_or_legal`, `confidence < confidenceThreshold`, or `human_review_required` triggers, `apply_routing_decision()` sets status `Pending Approval` and creates an `Approval`; otherwise it creates a prioritized `FollowUpTask`.
7. **Scheduling Loop (Customer Replies)**: Inbound customer replies trigger `SchedulingWorkflowService.process_customer_message()`. If scheduling intent is found and required details (`preferred_date`, `timezone`, `meeting_duration_minutes`, `customer_email`) are missing or ambiguous, it creates a clarification draft (`ai_draft`); otherwise it queries Google Calendar FreeBusy, applies workspace working hours/buffers/DST rules, and creates an `appointment_booking` approval.
8. **Double Human Approval**:
   - **Approval 1 (`appointment_booking`)**: `admin`/`manager` selects a slot and approves -> backend rechecks FreeBusy live -> creates Google Calendar event + Meet link -> saves `Appointment` (`booked`) -> generates confirmation email draft + `email_send` approval + `Notification`.
   - **Approval 2 (`email_send`)**: `admin`/`manager` reviews/edits and approves -> `EmailAdapter` dispatches confirmation email (unless `opted_out`) -> records `Activity`, `AuditLog`, and `Notification`.

```mermaid
flowchart TD
    A["Inbound Lead / Customer Reply"] --> B["Validate Signature & Idempotency"]
    B -->|Duplicate| Z1["Return duplicate_ignored"]
    B -->|New Event| C["Normalize Input & Check Lead Duplicates"]
    C --> D{"New Lead or Follow-up Reply?"}

    D -->|New Lead| E["LangGraph Qualification Graph"]
    E --> F["Extract JSON & Pydantic Validate"]
    F -->|Invalid| G["Bounded Single Repair Attempt"]
    G -->|Still Invalid / API Error| H["Deterministic Safe Fallback"]
    F -->|Valid| I["Deterministic Score Engine (70/30 Blend)"]
    H --> I
    I --> J{"Human Review Policy Triggered?"}
    J -->|Yes| K["Create Approval + Status: Pending Approval"]
    J -->|No| L["Create FollowUpTask (Hot / Warm / Cold)"]

    D -->|Follow-up Reply| M["LangGraph Scheduling Graph (DB Checkpointer)"]
    M --> N{"Scheduling Details Complete?"}
    N -->|Missing / Ambiguous| O["Save Clarification AI Draft"]
    N -->|Complete| P["Query Google Calendar FreeBusy + Apply Workspace Rules"]
    P --> Q["Interrupt: Create appointment_booking Approval"]
    Q -->|Admin/Manager Approves| R["Recheck FreeBusy & Create Calendar Event + Meet"]
    R --> S["Generate Confirmation Draft + email_send Approval"]
    S -->|Admin/Manager Approves| T["Send Email via EmailAdapter + Update Logs"]
```

---

## 5. Technology Stack

| Layer | Technologies Used (Verified in Repository) |
| --- | --- |
| **Frontend** | React 19 (`^19.0.0`), TypeScript (`^5.7.3`), Vite (`^7.3.x` runtime / `@vitejs/plugin-react` `^4.3.4`), Tailwind CSS v4 (`@tailwindcss/vite`), Radix UI primitives, Lucide React, TanStack Query (`^5.66.0`), Zustand (`^5.0.3`), React Router DOM (`^7.2.0`), React Hook Form (`^7.54.2`), Zod (`^3.24.2`), Recharts (`^2.15.1`), `@xyflow/react` (`^12.4.4`), Sonner (`^2.0.1`) |
| **Backend** | Python 3.11+, FastAPI (`>=0.115.0`), Uvicorn (`>=0.32.0`), Pydantic v2 (`>=2.10.0`), `pydantic-settings` (`>=2.7.0`), `email-validator`, SQLAlchemy 2.x (`>=2.0.36`), Alembic (`>=1.14.0`), `psycopg[binary]` v3 (`>=3.2.3`), `httpx` (`>=0.28.1`), `slowapi` (`>=0.1.9`) |
| **AI / LLM & Agents** | LangGraph (`>=0.2.60`), `langchain-core` (`>=0.3.28`), `langchain-google-genai` (`>=2.0.8`, default `gemini-flash-lite-latest`), `langchain-openai` (`>=0.2.14`, optional fallback `gpt-4o-mini`) |
| **Database** | **Supabase PostgreSQL** (production/local dev via SSL + PgBouncer Transaction Pooler support); SQLite in-memory for automated `pytest` runs |
| **Authentication & Crypto** | PyJWT (`>=2.10.0`) with HS256 access/refresh tokens + rotation, `argon2-cffi` (`>=23.1.0`), `cryptography.fernet` / `Fernet` (via dependency graph) for Google OAuth token encryption |
| **Optional Async Queue** | `redis` (`>=5.2.0`) and `celery` (`>=5.4.0`) — optional; default execution runs natively without Redis using FastAPI `BackgroundTasks` |
| **Testing & API Docs** | `pytest` (`>=8.3.4`), `pytest-asyncio` (`>=0.25.0`), FastAPI Swagger UI (`/docs`) & ReDoc (`/redoc`) |

---

## 6. Repository Structure

```text
agentic-lead-management/
├── README.md                              # Root project documentation
├── backend/
│   ├── README.md                          # Backend technical documentation
│   ├── API_CONTRACT.md                    # Concise API contract summary
│   ├── requirements.txt                   # Python dependencies
│   ├── .env.example                       # Environment variable template (no secrets)
│   ├── alembic.ini                        # Alembic configuration
│   ├── alembic/
│   │   ├── env.py                         # Migration runner using app.core.config & Base.metadata
│   │   └── versions/
│   │       ├── 0001_initial_schema.py     # Core tables (workspaces..outbox_events)
│   │       └── 0002_scheduling_and_notifications.py  # Scheduling, notifications & checkpoints
│   ├── app/
│   │   ├── main.py                        # FastAPI app, CORS, security headers, rate limiter, /health
│   │   ├── agents/                        # LangGraph qualification & scheduling graphs, prompts, providers, checkpointer
│   │   ├── api/                           # router.py + 17 versioned v1 API route modules
│   │   ├── core/                          # Settings, Argon2/JWT/Fernet security, dependencies, exceptions, logging
│   │   ├── database/                      # Base declarative class + SQLAlchemy SessionLocal/NullPool setup
│   │   ├── domain/                        # Enums and ALLOWED_STATUS_TRANSITIONS state machine
│   │   ├── integrations/                  # Calendar (Google), Email (SMTP/Resend), Instagram, Teams, Website adapters
│   │   ├── models/                        # SQLAlchemy 2.0 ORM models (20 tables)
│   │   ├── repositories/                  # Data access layer scoped by workspace_id
│   │   ├── schemas/                       # Pydantic v2 request/response DTOs
│   │   ├── services/                      # Business logic (Qualification, Scoring, Routing, Appointments, etc.)
│   │   ├── utils/                         # Idempotency, pagination, email/phone normalization & HMAC verification
│   │   └── workers/                       # Optional Celery tasks (qualification, outbox, followups)
│   ├── scripts/
│   │   └── seed_admin.py                  # Optional admin + sample lead bootstrap script
│   ├── tests/
│   │   ├── conftest.py                    # In-memory SQLite + FastAPI TestClient/AsyncClient fixtures
│   │   ├── api/                           # API contract tests
│   │   ├── integration/                   # Scheduling workflow, ingestion & outbox integration tests
│   │   └── unit/                          # Domain rules, LangGraph qualification, scheduling rules unit tests
│   └── test_*.py                          # Standalone ad-hoc verification scripts (prompt injection, repair, fallback)
└── frontend/
    ├── README.md                          # Frontend technical documentation
    ├── .env.example                       # Frontend API base URL template
    ├── index.html                         # HTML shell loading Inter font
    ├── package.json                       # npm dependencies and Vite scripts
    ├── tsconfig.json / tsconfig.app.json  # TypeScript configuration
    ├── vite.config.ts                     # Vite + Tailwind v4 + @ alias setup
    ├── public/logo.svg                    # Application logo mark
    └── src/
        ├── app/                           # App.tsx, QueryClient/Toaster providers, React Router config
        ├── components/                    # approvals, automation, charts, common, conversations, feedback, layout, tables, ui
        ├── features/                      # Page modules (Dashboard, Leads, Conversations, Approvals, Appointments, etc.)
        ├── layouts/                       # AuthLayout & DashboardLayout
        ├── lib/                           # Utility helpers (cn, formatting)
        ├── services/api/                  # Fetch client with automatic JWT refresh + endpoint wrappers
        ├── stores/                        # Zustand stores (authStore, uiStore)
        ├── styles/index.css               # Glassmorphism utilities & CSS design tokens (light/dark)
        └── types/index.ts                 # Shared TypeScript domain interfaces
```

---

## 7. Installation and Setup

### Prerequisites
- **Python 3.11+** (verified on Python 3.14)
- **Node.js 20+** and **npm**
- **Supabase project** (PostgreSQL connection string from *Project Settings → Database*)
- **Google Gemini API key** (or OpenAI API key)
- *(Optional)* Google Cloud OAuth 2.0 credentials for live Google Calendar booking and SMTP/Resend credentials for live email delivery

### 1. Clone Repository
```powershell
git clone <your-repository-url>
cd agentic-lead-management
```

### 2. Backend Setup (No Docker Required)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
*(Linux/macOS: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && cp .env.example .env`)*

Update `backend/.env` with your Supabase `DATABASE_URL`, `APP_SECRET_KEY`, `JWT_SECRET_KEY`, and `GEMINI_API_KEY` (see [Environment Variables](#8-environment-variables)), then run migrations and start Uvicorn:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
# Optional: seed initial Admin (alex.rivera@leadpilot.io) + sample leads if DB is empty
.\.venv\Scripts\python.exe -m scripts.seed_admin
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Frontend Setup
Open a second terminal:
```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

---

## 8. Environment Variables

### Backend (`backend/.env` from [`backend/.env.example`](backend/.env.example))

| Variable | Purpose | Required | Example Placeholder |
| --- | --- | --- | --- |
| `APP_ENV` | Runtime mode (`development`, `staging`, `production`, `test`) | Optional | `development` |
| `APP_NAME` | FastAPI OpenAPI title | Optional | `LeadPilot AI API` |
| `APP_SECRET_KEY` | General app secret & Fernet fallback key (>=16 chars) | **Required** | `<32-plus-char-random-secret>` |
| `DATABASE_URL` | Supabase PostgreSQL connection string | **Required** | `postgresql+psycopg://postgres.<REF>:<PASS>@aws-0-us-east-1.pooler.supabase.com:6543/postgres?sslmode=require` |
| `SUPABASE_URL` | Supabase project URL (optional metadata check) | Optional | `https://<PROJECT_REF>.supabase.co` |
| `SUPABASE_ANON_KEY` | Supabase anon key (unused by SQLAlchemy) | Optional | `""` |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service role key (unused by SQLAlchemy) | Optional | `""` |
| `REDIS_URL` | Celery broker/result URL; leave blank to run without Redis | Optional | `""` |
| `JWT_SECRET_KEY` | Signing key for JWT access & refresh tokens (>=16 chars) | **Required** | `<32-plus-char-jwt-secret>` |
| `JWT_ALGORITHM` | JWT algorithm | Optional | `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Access token TTL | Optional | `30` |
| `JWT_REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token TTL | Optional | `14` |
| `AI_PROVIDER` | Active LLM provider (`gemini`, `openai`, `none`) | **Required** | `gemini` |
| `GEMINI_API_KEY` | Google Gemini API key | Required if `AI_PROVIDER=gemini` | `<your-gemini-api-key>` |
| `GEMINI_MODEL` | Gemini model identifier | Optional | `gemini-flash-lite-latest` |
| `GEMINI_PROJECT_ID` | Optional GCP/Gemini project identifier | Optional | `<your-gcp-project-id>` |
| `OPENAI_API_KEY` | OpenAI API key | Required if `AI_PROVIDER=openai` | `<your-openai-api-key>` |
| `OPENAI_MODEL` | OpenAI chat model | Optional | `gpt-4o-mini` |
| `WEBSITE_WEBHOOK_SECRET` | Header secret (`X-Website-Secret`) for website webhooks | Required for webhooks | `<website-webhook-secret>` |
| `INSTAGRAM_APP_ID` | Meta Instagram App ID | Optional (live IG) | `<meta-app-id>` |
| `INSTAGRAM_APP_SECRET` | Meta App Secret (`X-Hub-Signature-256` HMAC) | Optional (live IG) | `<meta-app-secret>` |
| `INSTAGRAM_VERIFY_TOKEN` | Meta webhook `hub.verify_token` challenge token | Optional (live IG) | `<custom-verify-token>` |
| `INSTAGRAM_ACCESS_TOKEN` | Instagram Page Access Token | Optional (live IG) | `<page-access-token>` |
| `GOOGLE_CLIENT_ID` | Google OAuth 2.0 Web Client ID | Optional (live Calendar) | `<google-client-id>` |
| `GOOGLE_CLIENT_SECRET` | Google OAuth 2.0 Client Secret | Optional (live Calendar) | `<google-client-secret>` |
| `GOOGLE_REDIRECT_URI` | Google OAuth callback URL | Optional | `http://localhost:8000/api/v1/integrations/google-calendar/callback` |
| `GOOGLE_TOKEN_ENCRYPTION_KEY` | Dedicated base64 Fernet key for OAuth tokens | Optional (recommended) | `<fernet-base64-key>` |
| `EMAIL_PROVIDER` | Email transport (`none`, `smtp`, `resend`) | Optional | `smtp` |
| `EMAIL_FROM_ADDRESS` | Sender address for confirmation emails | Required if email enabled | `noreply@yourdomain.com` |
| `EMAIL_FROM_NAME` | Sender display name | Optional | `LeadPilot AI` |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USE_TLS` | SMTP server host, port, and STARTTLS toggle | Required if `smtp` | `smtp.gmail.com` / `587` / `true` |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | SMTP credentials | Required if `smtp` | `<smtp-user>` / `<smtp-pass>` |
| `RESEND_API_KEY` | Resend API bearer key | Required if `resend` | `<resend-api-key>` |
| `MICROSOFT_CLIENT_ID` / `MICROSOFT_CLIENT_SECRET` | Settings status placeholders for Teams | Optional | `""` |
| `FRONTEND_ORIGIN` | Allowed CORS origin(s) & OAuth redirect origin | Optional | `http://localhost:5173` |
| `ALLOW_INITIAL_ADMIN_REGISTER` | Permits creating initial workspace admin via `/auth/register` | Optional | `true` |
| `RATE_LIMIT_PER_MINUTE` | Per-IP API rate limit via `slowapi` | Optional | `120` |

### Frontend (`frontend/.env` from [`frontend/.env.example`](frontend/.env.example))

| Variable | Purpose | Required | Example Placeholder |
| --- | --- | --- | --- |
| `VITE_API_BASE_URL` | FastAPI API base URL | Optional (defaults to `http://localhost:8000/api/v1`) | `http://localhost:8000/api/v1` |

---

## 9. Application URLs

| Service | URL | Notes |
| --- | --- | --- |
| **Frontend UI** | `http://localhost:5173` | React + Vite dev server |
| **Backend API Root** | `http://localhost:8000/api/v1` | Versioned REST endpoints |
| **Swagger UI** | `http://localhost:8000/docs` | Interactive API tester (`tryItOutEnabled: true`) |
| **ReDoc** | `http://localhost:8000/redoc` | OpenAPI reference documentation |
| **Health Check** | `http://localhost:8000/health` | Verifies PostgreSQL `SELECT 1` and optional Redis ping |

---

## 10. Database Design

Defined across [backend/app/models/](backend/app/models/) and managed by Alembic migrations (`0001_initial_schema` and `0002_scheduling`). All domain tables enforce `workspace_id` foreign-key isolation.

| Table | Purpose |
| --- | --- |
| `workspaces`, `users`, `refresh_tokens` | Multi-tenant workspace root, Argon2 user accounts + RBAC roles, and revocable/rotatable hashed refresh tokens. |
| `leads`, `lead_notes` | Core lead lifecycle (`lead_code`, normalized email/phone for deduplication, AI score/category/confidence/signals JSON, `status`, `opted_out`) and persisted internal notes. |
| `conversations`, `messages` | Lead-linked threads (unique `external_conversation_id` per workspace/source) and typed messages (`customer`, `human`, `ai_draft`, `system`, `note`, `subject`, `metadata`). |
| `approvals` | Human review items (`low_confidence`, `sensitive_request`, `complaint`, `human_requested`, `action_approval`, `appointment_booking`, `email_send`) with expiration and reviewer audit fields. |
| `appointments`, `appointment_slots` | Scheduled consultations, timezone, duration, Google `calendar_id`/`calendar_event_id`/`meeting_url`, idempotency key, and proposed FreeBusy slot options. |
| `notifications` | User/role-targeted alerts for 14 scheduling/approval/email notification types with `is_read` tracking. |
| `workflow_executions` | Telemetry for qualification & scheduling graph runs (`execution_status`, duration, extracted JSON, token usage). |
| `langgraph_checkpoints`, `langgraph_checkpoint_writes` | Persistent database-backed LangGraph state checkpoints for scheduling interrupts/resumes. |
| `activities`, `audit_logs` | Chronological lead/system timeline (`activities`) and immutable compliance/RBAC mutation logs (`audit_logs`). |
| `integrations`, `workspace_settings`, `follow_up_tasks` | Encrypted OAuth credentials (`integrations`), workspace scoring/AI/privacy/scheduling policies (`workspace_settings`), and human follow-up tasks. |
| `webhook_events`, `outbox_events` | Inbound `(provider, external_event_id)` deduplication table and transactional outbox event queue with retry/dead-letter states. |

```mermaid
erDiagram
    workspaces ||--o{ users : "has"
    users ||--o{ refresh_tokens : "owns"
    workspaces ||--o{ leads : "isolates"
    users ||--o{ leads : "owns"
    leads ||--o{ lead_notes : "has"
    leads ||--o{ conversations : "has"
    conversations ||--o{ messages : "contains"
    leads ||--o{ approvals : "triggers"
    conversations ||--o{ approvals : "references"
    leads ||--o{ appointments : "books"
    conversations ||--o{ appointments : "links"
    appointments ||--o{ appointment_slots : "proposes"
    appointments }o--|| approvals : "booking_approval"
    leads ||--o{ workflow_executions : "tracks"
    leads ||--o{ follow_up_tasks : "schedules"
    leads ||--o{ activities : "logs"
    workspaces ||--o{ notifications : "emits"
    workspaces ||--o{ integrations : "configures"
    workspaces ||--|| workspace_settings : "stores"
    workspaces ||--o{ audit_logs : "records"
    workspaces ||--o{ webhook_events : "deduplicates"
    workspaces ||--o{ outbox_events : "queues"
```

---

## 11. API Documentation

Interactive OpenAPI schemas and testing are available at `http://localhost:8000/docs`. See [backend/README.md#9-api-documentation](backend/README.md#9-api-documentation) for request/response details.

| Router Group | Base Path | Key Endpoints |
| --- | --- | --- |
| **Auth** | `/api/v1/auth` | `POST /register`, `POST /login`, `POST /refresh`, `POST /logout`, `GET /me`, `PATCH /me` |
| **Users & Team** | `/api/v1/users`, `/api/v1/team` | `GET /users`, `GET/POST /team`, `PATCH /team/{member_id}` |
| **Leads** | `/api/v1/leads` | `GET/POST /leads`, `GET/PATCH/DELETE /{lead_id}`, `POST /{lead_id}/qualify`, `/score`, `/assign`, `/change-status`, `GET /{lead_id}/activities`, `/conversations`, `/notes` CRUD |
| **Conversations** | `/api/v1/conversations` | `GET /`, `GET /{id}`, `GET/POST /{id}/messages`, `POST /{id}/draft`, `POST /{id}/messages/draft`, `POST /{id}/customer-reply`, `POST /{id}/read`, `PATCH /{id}/assign`, `PATCH /{id}/status` |
| **Messages** | `/api/v1/messages` | `POST /{message_id}/approve-and-send` |
| **Approvals** | `/api/v1/approvals` | `GET /`, `GET /{id}`, `POST /{id}/approve`, `/reject`, `/needs-info`, `/edit`, `/assign`, `/regenerate` |
| **Appointments** | `/api/v1/appointments` | `GET/POST /`, `GET /{id}`, `GET /{id}/availability`, `POST /{id}/search-slots`, `/select-slot`, `/reschedule`, `/cancel`, `/reconcile-meet` |
| **Integrations** | `/api/v1/integrations/google-calendar` | `GET /connect`, `GET /callback`, `GET /status`, `GET /calendars`, `POST /select-calendar`, `DELETE /disconnect` |
| **Notifications** | `/api/v1/notifications` | `GET /`, `PATCH /{notification_id}/read`, `PATCH /read-all` |
| **Webhooks** | `/api/v1/webhooks` | `POST /website`, `GET/POST /instagram`, `POST /inbound-message` |
| **Follow-ups, Automation, Analytics, Logs, Settings** | `/api/v1/followups`, `/automation`, `/analytics`, `/activity`, `/audit-logs`, `/settings` | `GET/POST /followups`, `/overdue`, `/{id}/complete`, `GET /automation/*`, `GET /analytics/*`, `GET /activity`, `GET /audit-logs`, `GET/PATCH /settings` |

---

## 12. AI Agent Architecture

LeadPilot AI strictly separates **LLM-assisted extraction/drafting** from **deterministic business control**:

| Responsibility | Execution Mode | Implementation |
| --- | --- | --- |
| Input sanitization & untrusted prompt wrapping | **Deterministic** | `normalize_input_node` + `<UNTRUSTED_CUSTOMER_INPUT>` delimiters in `qualification_prompts.py` / `scheduling_prompts.py` |
| Lead qualification attribute extraction & initial reasoning | **LLM-Assisted** (Gemini / OpenAI) | `extract_information` -> `AIQualificationStructured` JSON |
| Schema validation + single bounded repair attempt | **Deterministic + 1 LLM retry** | `validate_output` -> `validate_qualification_payload()` -> safe fallback |
| Score calculation, tier classification, confidence & policy gates | **Deterministic** | `compute_deterministic_score()` & `apply_routing_decision()` |
| Scheduling intent & date/time extraction (`AppointmentRequest`) | **LLM-Assisted + Heuristic Fallback** | `extract_scheduling_details` in `scheduling_graph.py` |
| Relative date ambiguity, past-date rejection, DST, working hours, buffers | **Deterministic** | `scheduling_rules.py` |
| Google Calendar FreeBusy, slot locking, Meet creation & email sending | **Deterministic + Human Gate** | `AppointmentService` + LangGraph `interrupt()` + DB checkpoints + `require_roles(ADMIN, MANAGER)` |

---

## 13. Lead Scoring

Implemented in [`backend/app/services/scoring_service.py`](backend/app/services/scoring_service.py) (`SCORING_RULE_VERSION = "rules-v1.0"`).

### Formula & Weights
Configurable per workspace via `workspace_settings.settings_json["scoring"]` (defaults totaling 100):
- **Budget Fit (`budgetWeight`: `30`)**: `1.0` for `>= $25k` / `approved` / `enterprise`, `0.72` for `$10k–$24k`, `0.45` for non-TBD specified budget, `0.25` when unknown/unspecified.
- **Timeline Urgency (`urgencyWeight`: `25`)**: `1.0` for immediate/ASAP/this month/`2–3 weeks`/`30 days`/`q1`, `0.68` for `1–2 months`/`4–6 weeks`/next month/quarter, `0.45` for other defined timelines, `0.25` when exploring/flexible.
- **Buying Intent & Requirement Clarity (`buyingIntentWeight`: `25`)**: Base `0.35` + `0.20` per matched technical keyword (`portal`, `mvp`, `integration`, `migration`, `automation`, `api`, `dashboard`, `app`, `platform`, `security`, `redesign`, `ai`) + `0.15` if description length `> 55` chars (capped at `1.0`).
- **Decision Maker (`decisionMakerWeight`: `12`)**: `1.0` if `true`, `0.5` if unknown (`None`), `0.2` if `false`.
- **Business Fit (`businessFitWeight`: `8`)**: `0.9` if a company name (other than `"independent"`) is present, else `0.55`.

$$\text{rule\_score} = \text{round}\left(\frac{\sum (\text{ratio}_i \times w_i)}{\sum w_i} \times 100\right)$$
$$\text{final\_score} = \text{clamp}_{0..100}\big(\text{round}(0.70 \times \text{rule\_score} + 0.30 \times \text{ai\_score})\big)$$

### Tier Thresholds & Human Review Triggers
- **Hot (`>= 75`)**: Ready for priority consultation (`FollowUpTask` due in 2 hours).
- **Warm (`52–74`)**: Qualified opportunity needing discovery & case studies (due in 1 day).
- **Cold (`< 52`)**: Early exploratory prospect routed to `Nurture` (due in 7 days).
- **Mandatory Human Review Overrides**: `requests_human`, `is_complaint`, `contains_sensitive_or_legal` (or matching workspace `sensitiveKeywords` like `hipaa, soc2, custom pricing, nda, sla, discount, legal, security audit`), or `ai_output.confidence < confidenceThreshold` (default `0.75`).

*Why this fits a technology-services consultancy:* Technical project buyers vary widely between urgent funded builds (e.g., `$45k` HIPAA portal in 3 weeks) and vague `"exploring ideas"` DMs. Anchoring `70%` of the score in transparent commercial/technical signals prevents prompt manipulation or LLM score inflation from misprioritizing sales engineering time.

---

## 14. Security and Guardrails

| Guardrail | Implementation Status | Verified Scope |
| --- | --- | --- |
| **JWT + Refresh Token Rotation & RBAC** | Implemented (`auth.py`, `dependencies.py`) | Tested via API contract suite (`test_auth_refresh_rotation_and_rbac`) |
| **Secret Webhook Authentication** | Implemented (`X-Website-Secret` & HMAC-SHA256 `X-Hub-Signature-256`) | Website secret tested in `test_api_contracts.py`; HMAC tested in `test_domain_rules.py` |
| **Prompt-Injection Delimiters & Sign-off Sanitizer** | Implemented (`<UNTRUSTED_CUSTOMER_INPUT>` + `sanitize_draft_signoff()`) | Tested in `test_ai_workflow.py` and standalone scripts (`test_prompt_injection.py`, `test_real_prompt_injection.py`) |
| **Strict Pydantic Schema Validation + Repair + Safe Fallback** | Implemented (`qualification_validator.py`, `scheduling.py`) | Tested in `test_ai_workflow.py` and `test_scheduling_rules.py` |
| **Opt-Out Delivery Enforcement** | Implemented across `ConversationService.send_message`, `generate_ai_draft`, and `AppointmentService.approve_and_send_email` | Tested in `test_api_contracts.py` (`test_lead_crud_opt_out_and_analytics_empty_and_populated`) |
| **Server-Enforced Approval Gate** | `require_roles(ADMIN, MANAGER)` on booking/email/decision routes | Tested in `test_appointment_workflow.py` and `test_ingestion_and_outbox.py` |
| **Encrypted OAuth Token Storage** | Fernet encryption (`encrypt_secret`/`decrypt_secret`) never returning tokens in API schemas | Encryption roundtrip tested in `test_scheduling_rules.py` |
| **Audit Logging & Workspace Isolation** | `workspace_id` scoped queries + `audit_logs` on mutations/decisions | Verified across integration and API contract tests |
| **Rate Limiting & Security Headers** | `slowapi` (`RATE_LIMIT_PER_MINUTE=120`) + `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` | Present in `main.py`; rate-limit exhaustion not load-tested in CI |

---

## 15. Testing

### Run Automated Backend Suite
The `pytest` suite runs deterministically against in-memory SQLite and mocked LLM/external API providers:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

**Verified Outcome (Last Run After Final Code Edits):** **22 passed in 15.80s** (0 failures, 0 skipped):
- **Unit Tests (`tests/unit/`)**: `test_ai_workflow.py` (5), `test_domain_rules.py` (4), `test_scheduling_rules.py` (4)
- **Integration Tests (`tests/integration/`)**: `test_appointment_workflow.py` (4), `test_ingestion_and_outbox.py` (2)
- **API Contract Tests (`tests/api/`)**: `test_api_contracts.py` (3)

*Note:* Standalone helper scripts (`backend/test_*.py`) also exist outside `tests/` for manual prompt-injection, repair, fallback, and cross-channel duplicate checks. No batch LLM benchmark evaluation runner is currently built into `tests/`.

### Run Frontend Typecheck & Production Build
```powershell
cd frontend
npm run lint
npm run build
```

**Verified Outcome (Last Run):** `tsc --noEmit` and `tsc -b && vite build` exited with code `0` (`dist/` built in 15.30s). *(No Vitest/Playwright unit/E2E suite is currently configured in `frontend/package.json`.)*

---

## 16. Current Limitations
1. **External Credentials Unconfigured by Default**: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `EMAIL_PROVIDER` (`smtp`/`resend`) credentials are blank in `.env.example`, so live Google OAuth/booking and real SMTP/Resend email delivery require manual credential setup before live testing.
2. **Instagram Graph API Outbound Dispatch**: Inbound DM webhooks validate signatures and normalize leads, but `InstagramAdapter.send_direct_message()` does not yet post to Meta's live Graph Send API (`status="queued_unverified"`).
3. **Outbound `OutboxEvent` / Appointment Reconciliation Scheduler**: `dispatch_pending_outbox_events` runs only when invoked by an optional Celery worker (`REDIS_URL` configured); without Redis/Celery, outbox events stay stored as `pending` in PostgreSQL.
4. **No Frontend Automated Test Suite**: `frontend/package.json` defines `dev`, `build`, `lint`, and `preview` scripts, without Jest/Vitest/Playwright tests.
5. **LocalStorage Token Storage**: JWT access/refresh tokens are stored in browser `localStorage` (`leadpilot_auth_session`) rather than `HttpOnly` cookies.

---

## 17. Future Improvements
- Implement live Meta Graph API DM dispatch inside `InstagramAdapter.send_direct_message()`.
- Add a lightweight FastAPI/asyncio background worker or cron task for `OutboxEvent` draining and periodic Google Calendar sync (`reconcile-meet`) without requiring Celery/Redis.
- Migrate refresh tokens from `localStorage` to `HttpOnly` `SameSite=Lax` cookies.
- Add an automated LLM qualification evaluation dataset runner under `backend/tests/` and Vitest + Playwright UI tests in `frontend/`.
- Add PII redaction helpers for structured logs and automated data retention archival.

---

## 18. Assessment Deliverables

| Deliverable | Repository Location / Status |
| --- | --- |
| **System & Agent Workflow Diagrams** | Embedded Mermaid diagrams in [System Architecture](#3-system-architecture), [End-to-End Workflow](#4-end-to-end-workflow), and [backend/README.md](backend/README.md) |
| **Prompt Pack** | Implemented directly in [qualification_prompts.py](backend/app/agents/prompts/qualification_prompts.py) and [scheduling_prompts.py](backend/app/agents/prompts/scheduling_prompts.py) |
| **Scoring Rubric** | Documented in [Lead Scoring](#13-lead-scoring) and implemented in [scoring_service.py](backend/app/services/scoring_service.py) |
| **Backend & Frontend Architecture Docs** | [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md) |
| **Evaluation Report** | *Placeholder — automated test verification covered in [Testing](#15-testing); standalone evaluation dataset report not yet checked into `docs/`* |
| **Mini PRD** | *Placeholder — add `docs/PRD.md` if required by assessment submission* |
| **Demo Video** | *Placeholder — insert walkthrough recording link here before final submission* |
| **Reflection** | *Placeholder — add technical trade-offs & lessons learned summary here before final submission* |

---

## 19. Author and Project Information

**LeadPilot AI** is designed and structured as an engineering assessment reference architecture demonstrating reliable agentic workflows: strict LLM output boundaries, deterministic commercial scoring, persistent LangGraph checkpoints, encrypted third-party OAuth integrations, and human-approved external actions backed by Supabase PostgreSQL.

- Backend technical guide: [backend/README.md](backend/README.md)
- Frontend technical guide: [frontend/README.md](frontend/README.md)
- API contract summary: [backend/API_CONTRACT.md](backend/API_CONTRACT.md)
