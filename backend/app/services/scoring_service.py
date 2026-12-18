import re
from dataclasses import dataclass
from typing import Any

from app.domain.enums import LeadCategory
from app.schemas.lead import AIQualificationStructured

SCORING_RULE_VERSION = "rules-v1.0"


@dataclass(frozen=True)
class DeterministicScoreResult:
    score: int
    category: LeadCategory
    explanation: str
    scoring_rule_version: str
    human_review_required: bool
    human_review_reason: str | None
    approval_type: str | None


def compute_deterministic_score(
    *,
    requirement: str,
    budget: str | None,
    timeline: str | None,
    decision_maker: bool | None,
    company: str | None,
    ai_output: AIQualificationStructured,
    settings_json: dict[str, Any],
) -> DeterministicScoreResult:
    """
    Deterministic business scoring engine.
    AI provides extracted evidence and confidence; business rules compute and bound the final score.
    """
    weights = settings_json.get("scoring", {})
    w_budget = int(weights.get("budgetWeight", 30))
    w_urgency = int(weights.get("urgencyWeight", 25))
    w_intent = int(weights.get("buyingIntentWeight", 25))
    w_dm = int(weights.get("decisionMakerWeight", 12))
    w_fit = int(weights.get("businessFitWeight", 8))
    total_weight = max(1, w_budget + w_urgency + w_intent + w_dm + w_fit)

    budget_text = (budget or ai_output.budget or "").lower()
    timeline_text = (timeline or ai_output.timeline or "").lower()
    req_text = (requirement or ai_output.requirement or "").lower()

    # 1. Budget fit (0..1)
    budget_ratio = 0.25
    if re.search(
        r"(\$?(?:2[5-9]|[3-9]\d|\d{3,})k|\$?(?:2[5-9]|[3-9]\d|\d{3,}),\d{3}|approved|enterprise)",
        budget_text,
    ):
        budget_ratio = 1.0
    elif re.search(
        r"(\$?(?:1\d|2[0-4])k|\$?(?:1\d|2[0-4]),\d{3})",
        budget_text,
    ):
        budget_ratio = 0.72
    elif budget_text and budget_text not in {"tbd", "not specified", "none", "unknown"}:
        budget_ratio = 0.45

    # 2. Timeline urgency (0..1)
    urgency_ratio = 0.25
    if re.search(r"(immediate|asap|this month|next week|2 weeks|3 weeks|30 days|urgent|q1)", timeline_text):
        urgency_ratio = 1.0
    elif re.search(r"(1-2 months|2 months|4-6 weeks|6 weeks|next month|quarter)", timeline_text):
        urgency_ratio = 0.68
    elif timeline_text and timeline_text not in {"exploring", "just exploring", "no rush", "flexible"}:
        urgency_ratio = 0.45

    # 3. Requirement clarity & buying intent (0..1)
    intent_keywords = (
        "portal",
        "mvp",
        "integration",
        "migration",
        "automation",
        "api",
        "dashboard",
        "app",
        "platform",
        "security",
        "redesign",
        "ai",
    )
    hits = sum(1 for kw in intent_keywords if kw in req_text)
    intent_ratio = min(1.0, 0.35 + hits * 0.2 + (0.15 if len(req_text) > 55 else 0.0))

    # 4. Decision maker (0..1)
    dm_flag = decision_maker if decision_maker is not None else ai_output.decision_maker
    dm_ratio = 1.0 if dm_flag is True else (0.5 if dm_flag is None else 0.2)

    # 5. Business fit (0..1)
    fit_ratio = 0.9 if (company and company.lower() != "independent") else 0.55

    raw_weighted = (
        budget_ratio * w_budget
        + urgency_ratio * w_urgency
        + intent_ratio * w_intent
        + dm_ratio * w_dm
        + fit_ratio * w_fit
    )
    rule_score = round((raw_weighted / total_weight) * 100)
    # Blend conservatively with AI score (70% deterministic rules, 30% AI evidence)
    final_score = max(0, min(100, round(rule_score * 0.7 + ai_output.score * 0.3)))

    if final_score >= 75:
        category = LeadCategory.HOT
    elif final_score >= 52:
        category = LeadCategory.WARM
    else:
        category = LeadCategory.COLD

    # Human review conditions
    ai_settings = settings_json.get("ai", {})
    privacy_settings = settings_json.get("privacy", {})
    confidence_threshold = float(ai_settings.get("confidenceThreshold", 75)) / 100.0
    sensitive_raw = str(privacy_settings.get("sensitiveKeywords", ""))
    sensitive_keywords = [k.strip().lower() for k in sensitive_raw.split(",") if k.strip()]

    combined_text = f"{req_text} {budget_text}".lower()
    matched_sensitive = [kw for kw in sensitive_keywords if kw and kw in combined_text]

    human_review_required = False
    human_review_reason: str | None = None
    approval_type: str | None = None

    if ai_output.requests_human:
        human_review_required = True
        human_review_reason = "Customer explicitly requested a human representative"
        approval_type = "human_requested"
    elif ai_output.is_complaint:
        human_review_required = True
        human_review_reason = "Complaint or negative sentiment detected"
        approval_type = "complaint"
    elif ai_output.contains_sensitive_or_legal or matched_sensitive:
        human_review_required = True
        kw_note = f" ({', '.join(matched_sensitive[:3])})" if matched_sensitive else ""
        human_review_reason = f"Sensitive, compliance, legal, or custom pricing request{kw_note}"
        approval_type = "sensitive_request"
    elif ai_output.confidence < confidence_threshold:
        human_review_required = True
        human_review_reason = (
            f"AI confidence ({round(ai_output.confidence * 100)}%) is below configured "
            f"{round(confidence_threshold * 100)}% threshold"
        )
        approval_type = "low_confidence"
    elif ai_output.human_review_required:
        human_review_required = True
        human_review_reason = ai_output.human_review_reason or "Action requires human oversight"
        approval_type = "action_approval"

    explanation = (
        f"Deterministic rule engine ({SCORING_RULE_VERSION}) computed {final_score}/100 "
        f"({category.value.upper()}): {ai_output.reason}"
    )

    return DeterministicScoreResult(
        score=final_score,
        category=category,
        explanation=explanation,
        scoring_rule_version=SCORING_RULE_VERSION,
        human_review_required=human_review_required,
        human_review_reason=human_review_reason,
        approval_type=approval_type,
    )
