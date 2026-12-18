# Mini PRD — LeadPilot AI
**Product:** Agentic Lead Management for a small technology-services business  
**Status:** Assessment prototype  
**Primary users:** Sales/operations owner, sales representative, human reviewer, prospective customer

## Problem
Inbound enquiries arrive through website forms and Instagram. Manual reading, copying, prioritization, and follow-up create delays, inconsistent qualification, and missed high-intent opportunities.

## Goals
1. Normalize inbound enquiries from at least two channels into one CRM record shape.
2. Extract need, budget, timeline, decision authority, company/location, and contact details.
3. Score Hot/Warm/Cold with reason, confidence, and evidence signals.
4. Trigger an appropriate next step while retaining a clear human takeover point.
5. Preserve status history and an audit trail for decisions and actions.

## Non-goals for this prototype
- Full production-grade Meta/Instagram approval and deployment.
- Autonomous negotiation, pricing, discounting, or contractual commitments.
- Unsupervised handling of legal complaints or sensitive cases.
- Claiming a meeting is booked without a trusted calendar confirmation.

## User journeys
**Sales owner:** reviews dashboard, sees prioritized leads, opens qualification reason/signals, accepts or edits a draft, takes over sensitive or low-confidence cases, and updates status.

**Prospective customer:** submits a website or Instagram-style enquiry, receives a relevant clarification or follow-up when permitted, and can request a human or opt out.

**Human reviewer:** receives a flagged lead with source context, extracted fields, model confidence, missing information, and reason for escalation; decides whether to contact, correct, or close it.

## Automation vs human responsibility
| Automated | Human-controlled |
|---|---|
| Webhook intake and normalization | Resolving ambiguous identity matches |
| Structured extraction and schema validation | Correcting disputed or sensitive information |
| Rule/AI-assisted scoring | Final decision on low-confidence or high-risk leads |
| Drafting constrained follow-up text | Approval/takeover for sensitive cases |
| Status/audit/activity recording | Commercial commitments and final meeting confirmation |

## Success metrics
- **Speed-to-lead:** median time from webhook receipt to first permitted response/draft.
- **Hot-lead recall:** correctly identified Hot cases / all labelled Hot cases.
- **Qualification extraction accuracy:** field-level exact/acceptable match across labelled fields.
- **Routing correctness:** cases sent to the expected route / all evaluated cases.
- **Handover acceptance rate:** human-review items accepted and actioned / items handed over.
- **Duplicate correctness:** repeated/cross-channel identities correctly detected and resolved.
- **Opt-out safety:** zero outbound messages after opt-out.
- **Reliability:** webhook success rate, retry recovery rate, and duplicate side-effect rate.

Targets should be set after a baseline evaluation; do not report unmeasured targets as achieved.

## Risks and mitigations
- **Hallucinated facts/commitments:** constrain prompts, validate structured output, use approved templates, and require trusted availability checks.
- **Prompt injection:** treat customer text as untrusted, test adversarial cases, and enforce policy in code.
- **False negatives on Hot leads:** monitor Hot recall and route uncertain cases to review.
- **Duplicate records:** normalized identity matching, idempotency keys, and database uniqueness; test concurrent requests.
- **Privacy:** synthetic data for evaluation, minimal collection, masked logs, secret management, and opt-out enforcement.
- **Delivery failures:** outbox, bounded retries, error queue, and visible delivery status.
- **Over-automation:** human takeover for complaints, legal threats, abusive messages, explicit human requests, and low confidence.

## Open decisions before production
Confirm real delivery provider, calendar integration, message limits, retention policy, concurrent idempotency recovery, duplicate merge policy, and exact human-review SLA.
