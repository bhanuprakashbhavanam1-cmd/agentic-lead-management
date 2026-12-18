from app.agents.state import QualificationGraphState
from app.schemas.lead import AIQualificationStructured
from app.services.scoring_service import compute_deterministic_score


def score_node(state: QualificationGraphState) -> dict:
    ai_dict = state.get("structured_output") or {}
    ai_struct = AIQualificationStructured.model_validate(ai_dict)
    settings_json = state.get("settings_json") or {}

    result = compute_deterministic_score(
        requirement=state.get("normalized_text", state.get("raw_requirement", "")),
        budget=state.get("budget"),
        timeline=state.get("timeline"),
        decision_maker=ai_struct.decision_maker,
        company=state.get("company"),
        ai_output=ai_struct,
        settings_json=settings_json,
    )

    human_required = result.human_review_required
    review_reason = result.human_review_reason
    approval_type = result.approval_type

    if state.get("validation_errors") and not human_required:
        human_required = True
        review_reason = "AI validation warning triggered safe human verification"
        approval_type = "low_confidence"

    return {
        "final_score": result.score,
        "final_category": result.category.value,
        "scoring_rule_version": result.scoring_rule_version,
        "explanation": result.explanation,
        "human_review_required": human_required,
        "human_review_reason": review_reason,
        "approval_type": approval_type,
    }
