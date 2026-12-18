# LeadPilot AI — Assessment Deliverables

## Project
LeadPilot AI is an agentic lead-management workflow for a technology-services business. It accepts website and Instagram-style enquiries, normalizes them, stores leads in Supabase, qualifies and scores them, and routes follow-up or human review.

## Stack and implementation notes
- Backend: Python / FastAPI
- Database: Supabase PostgreSQL
- Agent orchestration: LangGraph
- Structured qualification: Pydantic validation with one repair attempt and a conservative fallback
- Model provider observed in test evidence: Gemini (`gemini-flash-lite-latest`)
- Frontend: React-based dashboard (local development UI)
- No n8n is used.
- Instagram: adapter and webhook verification logic are implemented; live Meta delivery is not configured in the tested environment. Treat Instagram as simulated/adapter-level until Meta credentials and a real callback are verified.
- Follow-up delivery must be described as simulated/logged unless a real delivery provider is verified.

## Local setup
1. Clone the repository.
2. Create and activate a Python virtual environment in `backend`.
3. Install dependencies using the repository's dependency file.
4. Copy the environment template to `.env` and fill required values locally. Never commit secrets.
5. Start the API:
   `python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`
6. Open Swagger at `http://localhost:8000/docs`.
7. Start the frontend using the repository's package scripts; confirm exact command in the frontend `package.json`.

## Configuration
Document the exact variable names from the current `.env.example` before publishing. Do not paste real credentials into this README. At minimum, configuration includes database access, JWT/authentication secrets, AI provider credentials, webhook secrets, and optional Instagram/Meta credentials.

## Architecture
See `workflow.mmd` for the end-to-end flow. The workflow uses channel adapters, webhook idempotency, cross-channel duplicate lookup, CRM persistence, qualification, validation/repair/fallback, scoring, routing, and audit/activity records.

## Assumptions
- Instagram integration is simulated/adapter-level; live Meta API integration is optional in the assignment.
- Follow-up and booking actions must be labelled simulated unless actual provider delivery and calendar booking are evidenced.
- Synthetic lead data only is used for evaluation.
- Unknown budget, timeline, and decision authority are not assumed to be positive signals.
- Low confidence, complaints, legal/sensitive content, explicit human requests, and opt-out requests should be handled conservatively.
- A duplicate match is currently detected and surfaced; current evidence does not establish that cross-channel submissions are merged or blocked.
- Sequential webhook replay is verified; concurrent duplicate race behaviour remains unverified.

## Verification snapshot
Verified by runtime evidence shared during assessment preparation:
- Website webhook accepted a synthetic lead and persisted a normalized CRM record.
- Website webhook without the expected secret returned 401.
- Instagram adapter normalized a simulated message into the shared lead schema.
- Instagram GET verification challenge returned the expected challenge with a local verify token.
- Instagram POST with missing Meta credentials returned 503 (configuration guard); live Meta webhook not verified.
- Sequential replay of a webhook event returned `duplicate_ignored`.
- Cross-channel matching detected one potential duplicate, but created a second lead; merge/block is not verified.
- Pydantic structured-output repair and safe fallback were tested in isolated tests.
- Adversarial prompt-injection sample did not produce a Hot classification; malformed model output triggered fallback and human review.
- Valid status transition succeeded; invalid transition returned 422 and left the stored status unchanged.

## Known gaps / not yet evidenced
- End-to-end Hot booking conversation and actual calendar booking.
- Warm follow-up and Cold nurture execution and delivery.
- Opt-out enforcement and automated-message rate limit in runtime tests.
- Concurrent idempotency under simultaneous webhook requests.
- Error queue/retry behaviour for database and delivery failures.
- Full 30-case evaluation run, metrics, and prompt/model comparison.
- Live Instagram/Meta integration.
- Actual message delivery provider.
