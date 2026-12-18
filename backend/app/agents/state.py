from typing import Any, TypedDict


class QualificationGraphState(TypedDict, total=False):
    lead_id: str
    workspace_id: str
    customer_name: str
    email: str | None
    phone: str | None
    company: str | None
    location: str | None
    source: str
    raw_requirement: str
    budget: str | None
    timeline: str | None
    sender_name: str | None
    sender_company: str | None
    settings_json: dict[str, Any]

    # Normalized & extracted fields
    normalized_text: str
    raw_ai_response: str | None
    structured_output: dict[str, Any] | None
    validation_errors: list[str]
    repair_attempts: int
    missing_critical_info: bool
    model_name: str
    prompt_version: str

    # Deterministic scoring & routing
    final_score: int
    final_category: str
    scoring_rule_version: str
    explanation: str
    human_review_required: bool
    human_review_reason: str | None
    approval_type: str | None
    routed_branch: str
    suggested_draft: str
