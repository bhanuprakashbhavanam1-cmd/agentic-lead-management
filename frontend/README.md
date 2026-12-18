# LeadPilot AI — Frontend Documentation

macOS-inspired glassmorphism web application built with **React 19**, **TypeScript**, **Vite**, **Tailwind CSS v4**, **TanStack Query**, and **Zustand**, integrated with the LeadPilot AI FastAPI backend.

> **Related Docs:** [Root Project README](../README.md) · [Backend Documentation](../backend/README.md)

---

## Table of Contents

- [1. Frontend Overview](#1-frontend-overview)
- [2. Technology Stack](#2-technology-stack)
- [3. Frontend Directory Structure](#3-frontend-directory-structure)
- [4. UI Architecture](#4-ui-architecture)
- [5. Application Pages](#5-application-pages)
- [6. UI Design System](#6-ui-design-system)
- [7. Frontend Installation](#7-frontend-installation)
- [8. Environment Variables](#8-environment-variables)
- [9. API Integration](#9-api-integration)
- [10. Authentication Flow](#10-authentication-flow)
- [11. Main User Workflows](#11-main-user-workflows)
- [12. Responsive Design and Accessibility](#12-responsive-design-and-accessibility)
- [13. Testing](#13-testing)
- [14. Troubleshooting](#14-troubleshooting)
- [15. Future Improvements](#15-future-improvements)

---

## 1. Frontend Overview

The frontend delivers the workspace command center for sales agents, managers, and administrators:
- Monitors KPIs, AI qualification confidence distributions, and conversion funnels from live backend analytics endpoints.
- Provides a full lead management CRM (search, filtering, pagination, inline AI qualification, status updates, and internal notes).
- Hosts a multi-column **Conversations Inbox** for customer threads, AI reply drafting, customer availability testing, and appointment telemetry.
- Implements a human-in-the-loop **Approval Center** (`/approvals`) supporting qualification overrides, Google Calendar slot selection (`appointment_booking`), and editable confirmation emails (`email_send`), plus an **Appointments** schedule manager (`/appointments`).

---

## 2. Technology Stack

All packages verified in [`package.json`](package.json):

| Category | Packages & Versions |
| --- | --- |
| **Core UI** | `react` (`^19.0.0`), `react-dom` (`^19.0.0`), `typescript` (`^5.7.3`) |
| **Build Tool** | Vite (`@vitejs/plugin-react` `^4.3.4`, TypeScript `tsc -b`) |
| **Styling** | Tailwind CSS v4 (`tailwindcss` `^4.0.9`, `@tailwindcss/vite`), `tailwind-merge`, `clsx`, `class-variance-authority` |
| **UI Primitives & Icons** | Radix UI (`checkbox`, `dialog`, `dropdown-menu`, `popover`, `scroll-area`, `select`, `separator`, `slot`, `switch`, `tabs`, `tooltip`), `lucide-react` (`^0.475.0`) |
| **State & Server Cache** | `@tanstack/react-query` (`^5.66.0`), `zustand` (`^5.0.3`) |
| **Routing** | `react-router-dom` (`^7.2.0`) |
| **Forms & Validation** | `react-hook-form` (`^7.54.2`), `@hookform/resolvers` (`^5.0.1`), `zod` (`^3.24.2`) |
| **Visualizations & Flows** | `recharts` (`^2.15.1`), `@xyflow/react` (`^12.4.4`) |
| **Utilities & Toasts** | `date-fns` (`^4.1.0`), `sonner` (`^2.0.1`) |

---

## 3. Frontend Directory Structure

```text
frontend/
├── .env.example                           # Backend API URL template
├── README.md                              # This document
├── index.html                             # HTML root + Inter Google Font
├── package.json                           # Dependencies and npm scripts
├── tsconfig.json / tsconfig.app.json      # Strict TypeScript configs
├── vite.config.ts                         # Vite + Tailwind v4 + @/* path alias
├── public/
│   └── logo.svg                           # Brand icon
└── src/
    ├── main.tsx                           # React root mount + styles import
    ├── vite-env.d.ts                      # Vite client env types
    ├── app/
    │   ├── App.tsx                        # RouterProvider wrapped in AppProviders
    │   ├── providers.tsx                  # QueryClientProvider + Sonner Toaster
    │   └── router.tsx                     # ProtectedRoute + page routing table
    ├── layouts/
    │   ├── AuthLayout.tsx                 # Centered glass shell for /login
    │   └── DashboardLayout.tsx            # Sidebar + TopNavigation + CommandSearch + Outlet
    ├── components/
    │   ├── approvals/                     # ApprovalCard.tsx (booking slots, email editor, AI review)
    │   ├── automation/                    # WorkflowNode.tsx (React Flow node card)
    │   ├── charts/                        # ChartContainer.tsx
    │   ├── common/                        # GlassCard, MetricCard, StatusBadge, LeadScoreBadge,
    │   │                                  # SourceBadge, ConfidenceIndicator, AIInsightCard,
    │   │                                  # ActivityTimeline, SlideOverPanel, SearchInput,
    │   │                                  # FilterDropdown, DateRangePicker
    │   ├── conversations/                 # ConversationMessage.tsx, MessageComposer.tsx
    │   ├── feedback/                      # LoadingState, EmptyState, ErrorState, ConfirmationDialog
    │   ├── layout/                        # AppSidebar, TopNavigation, NotificationPanel,
    │   │                                  # CommandSearchDialog, UserProfileMenu, PageContainer, PageHeader
    │   ├── tables/                        # DataTable.tsx
    │   └── ui/                            # Radix-backed primitive components (button, input, dialog, etc.)
    ├── features/                          # Feature page modules (listed below)
    ├── services/
    │   ├── adapters/                      # Empty folder reserved for future client adapters
    │   └── api/                           # client.ts + domain API wrappers
    ├── stores/
    │   ├── authStore.ts                   # JWT access/refresh tokens + user persisted in localStorage
    │   └── uiStore.ts                     # Theme (light/dark), sidebar collapse, mobile menu, Cmd+K dialog
    ├── lib/
    │   └── utils.ts                       # cn() Tailwind helper & formatting utilities
    ├── styles/
    │   └── index.css                      # CSS variables, ambient backgrounds, glass-surface classes
    └── types/
        └── index.ts                       # Shared TypeScript interfaces synced with FastAPI schemas
```

---

## 4. UI Architecture

- **Application Shell (`DashboardLayout`)**: Combines a collapsible `AppSidebar` (showing live pending approval & unread conversation badges), a sticky glassmorphic `TopNavigation` bar (breadcrumbs, `Cmd/Ctrl+K` `CommandSearchDialog`, live `NotificationPanel` bell, theme switcher, help popover, `UserProfileMenu`), and a scrollable main `<Outlet />`.
- **Provider Composition (`AppProviders`)**: Configures `QueryClient` (`staleTime: 60_000`, `retry: 1`) and `Sonner` toast notifications synced with the active theme.
- **Route Guarding (`ProtectedRoute` in `src/app/router.tsx`)**: Redirects unauthenticated visitors lacking `accessToken` in `useAuthStore` to `/login`.

---

## 5. Application Pages

Routes verified in [`src/app/router.tsx`](src/app/router.tsx):

| Route | Component | Purpose |
| --- | --- | --- |
| `/login` | `LoginPage` | Sign in or register initial workspace & administrator account |
| `/dashboard` | `DashboardPage` | Executive KPI summary, lead charts, pending approvals preview, and recent activities |
| `/leads` | `LeadsPage` | Server-paginated lead directory, search/filter/sort, add-lead modal, CSV export, bulk status/delete |
| `/leads/:id` | `LeadDetailsPage` | Complete lead profile, AI score/signals breakdown, status transition control, Re-qualify, conversations & notes CRUD |
| `/conversations` | `ConversationsPage` | 3-column inbox distinguishing `customer`, `human`, `ai_draft`, `system`, and `note` items; draft generator, customer reply tester, and appointment status widget |
| `/approvals` | `ApprovalsPage` | Human review queue for qualification flags, interactive calendar slot picker (`appointment_booking`), and editable confirmation email sender (`email_send`) |
| `/appointments` | `AppointmentsPage` | Dedicated schedule tracker (`upcoming`, `completed`, `cancelled`, `pending`) with Google Meet links, calendar IDs, Meet reconciliation, reschedule, and cancel modals |
| `/automation` | `AutomationPage` | Interactive `@xyflow/react` pipeline map paired with live `WorkflowExecution` telemetry |
| `/activity` | `ActivityPage` (`mode="activity"`) | Chronological workspace AI/Human/System activity stream |
| `/audit-logs` | `ActivityPage` (`mode="audit"`) | Immutable workspace mutation and approval audit trail |
| `/analytics` | `AnalyticsPage` | Recharts conversion funnel, source performance, qualification tier distribution, and owner metrics |
| `/team` | `TeamPage` | Team member directory, role badges, invite user dialog, and lead workload stats |
| `/settings` | `SettingsPage` | Google Calendar OAuth Connect/Disconnect/Calendar selector, workspace scheduling rules (timezone, working days/hours, durations, buffers), scoring weights, and AI confidence thresholds |

*(Fallback `*` routes redirect to `/dashboard`.)*

---

## 6. UI Design System

Implemented in [`src/styles/index.css`](src/styles/index.css):
- **Glassmorphism Language**: `.macos-ambient-bg` layered radial gradients paired with `.glass-surface` (`backdrop-filter: blur(24px)`), `.glass-surface-strong` (`backdrop-filter: blur(28px)`), and `.solid-surface`.
- **Light & Dark Theme Tokens**: Driven by CSS custom properties (`--bg-canvas`, `--surface-primary`, `--surface-glass`, `--accent-primary: #7167F8` / `#8178FA`, `--accent-secondary: #A78BFA`, `--success: #16A37A`, `--warning: #E9A23B`, `--danger: #E45B65`, `--info: #5595E8`) and Tailwind v4 `@custom-variant dark`.
- **Typography**: `Inter` (`-apple-system`, `BlinkMacSystemFont`, `SF Pro Text`, `Segoe UI`) with OpenType stylistic sets (`cv02`, `cv03`, `cv04`, `cv11`).
- **Reusable Surfaces**: `GlassCard`, `MetricCard`, `DataTable`, `SlideOverPanel`, Radix `Dialog`/`Popover`/`Select`/`Tabs`, and semantic status/score badges.

---

## 7. Frontend Installation

Commands verified against [`package.json`](package.json):

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Available npm scripts:
- `npm run dev` — Start Vite development server (`http://localhost:5173`)
- `npm run lint` — Run TypeScript typechecking (`tsc --noEmit`)
- `npm run build` — Run TypeScript project build (`tsc -b`) and bundle with Vite (`dist/`)
- `npm run preview` — Preview built production assets locally

---

## 8. Environment Variables

Configure `frontend/.env` from [`frontend/.env.example`](frontend/.env.example):

| Variable | Purpose | Required | Default / Placeholder |
| --- | --- | --- | --- |
| `VITE_API_BASE_URL` | FastAPI backend API base URL | Optional (falls back to `http://localhost:8000/api/v1`) | `http://localhost:8000/api/v1` |

---

## 9. API Integration

Implemented in [`src/services/api/client.ts`](src/services/api/client.ts) and typed domain modules (`leads.api.ts`, `conversations.api.ts`, `approvals.api.ts`, `scheduling.api.ts`, `auth.api.ts`, `analytics.api.ts`, `activity.api.ts`, `automation.api.ts`, `settings.api.ts`, `team.api.ts`):
- **Auth Headers**: `apiRequest()` attaches `Authorization: Bearer <accessToken>` from `useAuthStore` when `skipAuth` is false.
- **Token Persistence**: `useAuthStore` stores `{ accessToken, refreshToken, user }` under `localStorage["leadpilot_auth_session"]`.
- **Single-Flight Refresh**: On HTTP `401`, `attemptTokenRefresh()` deduplicates concurrent refresh requests via a shared `refreshPromise`, calls `POST /auth/refresh`, updates Zustand + `localStorage`, and replays the failed request seamlessly (or clears the session on failure).
- **Error Formatting**: Parses FastAPI `{ error: { code, message, details } }` payloads, flattening Pydantic `validation_error` field messages into readable `ApiError` instances displayed via Sonner toasts or inline alerts.
- **Data Synchronization**: TanStack Query hooks manage loading/error states and invalidate affected query keys (`leads`, `approvals`, `conversations`, `appointments`, `notifications`, `settings`) on mutations.

---

## 10. Authentication Flow

```mermaid
sequenceDiagram
    actor User
    participant LoginUI as LoginPage (/login)
    participant AuthStore as useAuthStore (Zustand + localStorage)
    participant ApiClient as apiRequest (client.ts)
    participant Backend as FastAPI (/api/v1/auth)

    User->>LoginUI: Submit email & password
    LoginUI->>Backend: POST /auth/login
    Backend-->>LoginUI: 200 TokenResponse (access_token, refresh_token, user)
    LoginUI->>AuthStore: setSession(TokenResponse)
    LoginUI->>User: Redirect to /dashboard (ProtectedRoute passes)

    User->>ApiClient: Protected API call
    ApiClient->>Backend: Request with Bearer access_token
    alt Access token expired (401)
        Backend-->>ApiClient: 401 Unauthorized
        ApiClient->>Backend: POST /auth/refresh (refresh_token)
        Backend-->>ApiClient: New rotating TokenResponse
        ApiClient->>AuthStore: setSession(new tokens)
        ApiClient->>Backend: Retry original request with new access_token
    end
    Backend-->>ApiClient: 200 JSON response
```

---

## 11. Main User Workflows

1. **Register / Sign In**: Create the first workspace admin or sign in as an existing team member at `/login`.
2. **Dashboard Monitoring**: Track active leads, Hot/Warm/Cold distribution, conversion metrics, and open approval alerts on `/dashboard`.
3. **Create & Qualify Leads**: Add leads on `/leads`, open `/leads/:id` to inspect AI signals/confidence, re-run LangGraph qualification, add internal notes, or change lifecycle status via validated transitions.
4. **Conversations Inbox**: Inspect customer vs. AI-draft vs. human vs. system events on `/conversations`, generate personalized drafts, send approved human messages (blocked automatically if `opted_out`), or test customer scheduling replies.
5. **Approve Bookings & Emails**: Review flagged qualifications, pick a Google Calendar slot (`appointment_booking`), and edit/approve confirmation emails (`email_send`) on `/approvals`.
6. **Appointments & Calendar Settings**: Connect Google Calendar OAuth and configure workspace timezone/hours/buffers on `/settings`; track booked meetings, Meet URLs, cancellations, and reschedules on `/appointments`.
7. **Automation & Logs**: Inspect live LangGraph execution traces on `/automation`, AI/System activities on `/activity`, and audit records on `/audit-logs`.

---

## 12. Responsive Design and Accessibility

- **Responsive Navigation**: Desktop collapsible `AppSidebar` (`lg:` breakpoint) switches to a slide-over mobile drawer toggled via the header `Menu` button (`TopNavigation`).
- **Keyboard & Semantic Primitives**: Uses Radix UI accessible primitives (`Dialog`, `DropdownMenu`, `Popover`, `Tabs`, `Tooltip`), `aria-label` attributes on icon controls, `aria-label="Breadcrumb"`, and global `Cmd+K` / `Ctrl+K` quick-search shortcut (`CommandSearchDialog`).

---

## 13. Testing

Run TypeScript typechecking and production bundle verification:

```powershell
cd frontend
npm run lint
npm run build
```

**Verified Status:** Both `npm run lint` (`tsc --noEmit`) and `npm run build` (`tsc -b && vite build`) exit with code `0`. Automated component/E2E browser tests (Vitest / Playwright) are not yet installed in `frontend/package.json`.

---

## 14. Troubleshooting

- **Backend Unavailable / Network Error**: Confirm FastAPI is running on port `8000` (`http://localhost:8000/health`) and `VITE_API_BASE_URL` in `frontend/.env` points to `http://localhost:8000/api/v1`.
- **CORS Blocked in Browser**: Ensure `FRONTEND_ORIGIN` in `backend/.env` matches the exact Vite URL (`http://localhost:5173`, or comma-separated origins).
- **Repeated Redirects to `/login`**: Clear stale browser `localStorage` key `leadpilot_auth_session` if the backend database or `JWT_SECRET_KEY` was reset.
- **Google Calendar Connect Error**: Verify `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` are populated in `backend/.env` and signed in as an `admin` or `manager`.
- **Build Failure After Dependency Change**: Delete `node_modules` / `dist` and run `npm install && npm run build`.

---

## 15. Future Improvements

- Add Vitest unit tests for stores/components and Playwright end-to-end UI tests covering login, lead qualification, booking approval, and email approval.
- Move session persistence out of `localStorage` when migrating to `HttpOnly` cookie refresh tokens.
- Split the large single Vite bundle (`dist/assets/*.js`) with route-level `React.lazy()` code splitting.
- Replace Vite's default chunk warning threshold by lazy-loading `@xyflow/react` and `recharts` on `/automation` and `/analytics`.
