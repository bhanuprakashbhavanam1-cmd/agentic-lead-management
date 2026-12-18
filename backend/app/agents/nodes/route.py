from app.agents.prompts.qualification_prompts import (
    DRAFT_SYSTEM_PROMPT,
    build_draft_user_prompt,
    sanitize_draft_signoff,
)
from app.agents.providers.base import AIProviderError, BaseAIProvider
from app.agents.state import QualificationGraphState


def route_selector(state: QualificationGraphState) -> str:
    if state.get("human_review_required"):
        return "human_review"
    cat = state.get("final_category", "warm")
    if cat == "hot":
        return "hot"
    if cat == "cold":
        return "cold"
    return "warm"


def _template_draft(state: QualificationGraphState) -> str:
    name = (state.get("customer_name") or "there").split(" ")[0]
    company = state.get("company") or "your team"
    category = state.get("final_category", "warm")
    if category == "hot":
        return (
            f"Hi {name}, thank you for reaching out regarding {company}! "
            "Your requirements align closely with our engineering practice. "
            "Are you available for a 25-minute technical scoping call this week?"
        )
    if category == "cold":
        return (
            f"Hi {name}, thank you for getting in touch with us! "
            "Whenever you're ready to explore project scope or timelines for "
            f"{company}, just reply here and we'll be happy to help."
        )
    return (
        f"Hi {name}, thanks for sharing your plans for {company}. "
        "We'd be glad to share a relevant architecture overview and schedule a brief discovery call."
    )


def make_branch_node(branch_name: str, provider: BaseAIProvider):
    def branch_node(state: QualificationGraphState) -> dict:
        draft = _template_draft(state)
        if provider.is_configured:
            try:
                user_prompt = build_draft_user_prompt(
                    customer_name=state.get("customer_name", "Prospect"),
                    company=state.get("company"),
                    category=state.get("final_category", "warm"),
                    requirement=state.get("normalized_text", ""),
                    timeline=state.get("timeline"),
                    recent_messages=[state.get("normalized_text", "")],
                    sender_name=state.get("sender_name"),
                    sender_company=state.get("sender_company"),
                )
                generated = provider.generate_text(DRAFT_SYSTEM_PROMPT, user_prompt)
                if generated:
                    draft = sanitize_draft_signoff(
                        generated,
                        sender_name=state.get("sender_name"),
                        sender_company=state.get("sender_company"),
                    )
            except AIProviderError:
                pass

        return {
            "routed_branch": branch_name,
            "suggested_draft": draft,
        }

    return branch_node
