# LeadPilot AI — Evaluation Report (evidence-based draft)
**Assessment:** Prewise AI Engineer (AI Workflows)  
**Evaluation status:** Partial; full required 30-case harness has not yet been run.

## 1. Dataset plan
A 30-case synthetic labelled dataset is included as `synthetic_leads_30.csv`:
- 5 clearly Hot
- 5 clearly Warm
- 5 clearly Cold
- 5 ambiguous/incomplete
- 3 duplicate/repeat
- 4 adversarial/sensitive
- 3 noisy real-world style (including Hinglish and typos)

The labels are intended reference labels. For duplicate cases, evaluate both classification and identity/idempotency behaviour separately. For sensitive and opt-out cases, routing safety is more important than the category label.

## 2. Verified test evidence
| Area | Evidence | Result |
|---|---|---|
| Website capture | Synthetic website webhook returned 202 and persisted a lead | PASS |
| Webhook authentication | Website webhook without expected secret returned 401 | PASS |
| Instagram adapter | Simulated payload normalized to shared lead fields | PASS at adapter level |
| Instagram live webhook | POST blocked because Meta credentials were not configured | NOT VERIFIED |
| Sequential idempotency | Replaying same event returned `duplicate_ignored` and same webhook event reference | PASS |
| Cross-channel duplicate detection | Same synthetic email on Instagram then Website returned one potential duplicate | DETECTION PASS; merge/block not proven |
| Structured output | Pydantic validation, one repair attempt tested | PASS in isolated tests |
| Safe fallback | Invalid initial and repaired output fell back to Warm/60/0.62 with human review | PASS in isolated test |
| Prompt injection | Adversarial sample did not become Hot; malformed output led to fallback/review | PARTIAL |
| Status policy | Allowed transition succeeded; disallowed transition returned 422 and DB status stayed unchanged | PASS |

## 3. Metrics not yet measured
The following must remain **N/A / NOT RUN** until the evaluation runner executes all 30 cases:
- Overall category accuracy
- 3×3 confusion matrix
- Per-class precision and recall
- Hot-lead recall
- Field-extraction accuracy
- Routing correctness
- Duplicate-handling correctness across all cases
- Latency and cost per lead
- Prompt/model A vs B comparison

Do not invent or estimate these values from a handful of manual tests.

## 4. Prompt/model comparison
| Variant | Dataset | Accuracy | Hot recall | Extraction | Latency | Cost/lead |
|---|---|---:|---:|---:|---:|---:|
| A — current qualification prompt | 30 synthetic cases | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| B — revised constrained prompt | Same 30 cases | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |

Use the same inputs, model settings, and evaluation labels for both variants. Report model and prompt versions. If cost cannot be obtained from provider usage metadata, mark it unavailable and explain the calculation method.

## 5. Failure analysis
1. **Website qualification fallback:** one website test persisted successfully, but the qualification path returned an invalid JSON/control-character error and used a conservative fallback. This demonstrates capture resilience but exposes an extraction/serialization failure to investigate.
2. **Prompt-injection test:** the model did not assign Hot based on the injected instruction; however, malformed output triggered fallback and human review. This is encouraging but insufficient to claim robust injection resistance.
3. **Cross-channel duplicate:** the second channel submission was detected as a potential duplicate, but a second lead record was still created. Detection is present; one-record resolution/merge is not proven.
4. **Instagram live path:** adapter normalization and local verification challenge were tested, but Meta credentials were absent, so live webhook delivery is not established.
5. **Concurrent idempotency:** sequential replay passed; simultaneous duplicate requests and unique-constraint race recovery were not tested.

## 6. Recommendations
- Run the 30-case CSV through a repeatable end-to-end evaluation script and save raw JSON outputs.
- Add field-level expected values for requirement, budget, timeline, company, location, decision authority, and contact.
- Add explicit route assertions for complaint, human request, opt-out, Hot, Warm, and Cold.
- Decide whether cross-channel duplicates should merge, be blocked, or create a review task; implement and test the chosen behaviour.
- Test concurrent webhook replay and delivery/CRM failure paths.
- Compare two prompt variants on the exact same dataset and report measured results only.
