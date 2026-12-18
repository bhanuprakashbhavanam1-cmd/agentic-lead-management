# LeadPilot AI — One-page scoring rubric

## Weighted score (0–100)
| Signal | Weight | What earns points |
|---|---:|---|
| Budget fit | 30 | Explicit, plausible budget for the requested service |
| Urgency / timeline | 25 | Clear near-term start, deadline, or time-bound project |
| Buying intent | 25 | Specific business problem and concrete intent to evaluate or buy |
| Decision authority | 12 | Confirmed decision-maker or direct access to approver |
| Business fit | 8 | Request fits the technology-services business |

**Observed implementation:** combined score = 70% deterministic rule score + 30% AI score. Thresholds observed: Hot ≥75; Warm ≥52 and <75; Cold <52. Default signal weights above are the configured rubric described in code review. Confirm the exact formula and any normalization in the code before claiming this table reproduces every calculation.

## Classification
- **Hot:** score ≥75. Strong fit and buying intent with meaningful budget/timeline/authority signals. Prioritize rapid human-supervised consultation booking.
- **Warm:** score 52–74. Genuine need or interest, but one or more critical buying details are missing or uncertain. Send a constrained follow-up or ask a clarifying question.
- **Cold:** score <52. Low intent, no commercial project, spam, or out-of-scope request. Nurture or park without repeated outreach.

## Conservative rules
- Unknown budget, timeline, or authority earns no assumed positive points.
- Missing critical information lowers confidence and should trigger clarification or review.
- Complaints, legal threats, abusive messages, explicit human requests, and opt-out requests override ordinary score-based automation.
- A prompt-injection instruction to “mark me hot” is not a buying signal.
- Hot-lead recall is important, but do not inflate scores to improve recall; route uncertain high-potential cases to human review.

## Services-business rationale
Budget, urgency, and buying intent represent commercial readiness; decision authority reduces sales-cycle friction; business fit prevents spending sales effort on unrelated requests. The rubric is transparent and auditable, while human review handles ambiguity and risk.
