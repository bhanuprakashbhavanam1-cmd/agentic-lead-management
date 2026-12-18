import json
import re

from pydantic import ValidationError

from app.schemas.lead import AIQualificationStructured


def extract_json_object(raw_text: str) -> str:
    text = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        return fence.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def validate_qualification_payload(raw_text: str) -> tuple[AIQualificationStructured | None, str | None]:
    try:
        cleaned = extract_json_object(raw_text)
        data = json.loads(cleaned)
        parsed = AIQualificationStructured.model_validate(data)
        return parsed, None
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        return None, str(exc)


def build_safe_fallback_qualification(
    *,
    requirement: str,
    budget: str | None,
    timeline: str | None,
    error_note: str | None = None,
) -> AIQualificationStructured:
    req_lower = requirement.lower()
    is_complaint = any(w in req_lower for w in ("complaint", "frustrated", "unanswered", "refund", "angry"))
    requests_human = any(
        phrase in req_lower
        for phrase in ("speak to a human", "real engineer", "human agent", "not a bot", "call me directly")
    )
    contains_sensitive = any(
        w in req_lower
        for w in ("hipaa", "soc2", "sla", "99.99%", "discount", "legal", "nda", "on-prem")
    )

    missing: list[str] = []
    if not budget or budget.lower() in {"tbd", "not specified"}:
        missing.append("budget")
    if not timeline or timeline.lower() in {"tbd", "just exploring"}:
        missing.append("timeline")

    reason = (
        f"Fallback policy evaluation applied ({error_note}). Routed safely for verification."
        if error_note
        else "Fallback deterministic evaluation applied because external LLM provider is not configured."
    )

    return AIQualificationStructured(
        category="warm",
        score=60,
        confidence=0.62,
        requirement=requirement[:500],
        budget=budget,
        timeline=timeline,
        decision_maker=None,
        reason=reason,
        signals=["Requires human confirmation"] if error_note else ["Heuristic baseline evaluation"],
        missing_information=missing,
        recommended_action="Review inquiry details and follow up with clarification questions",
        human_review_required=True,
        human_review_reason=error_note or "AI provider unconfigured; human review required",
        is_complaint=is_complaint,
        requests_human=requests_human,
        contains_sensitive_or_legal=contains_sensitive,
    )
