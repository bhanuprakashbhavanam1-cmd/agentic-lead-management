import re

from app.agents.prompts.qualification_prompts import (
    QUALIFICATION_PROMPT_VERSION,
    QUALIFICATION_SYSTEM_PROMPT,
    build_qualification_user_prompt,
)
from app.agents.providers.base import AIProviderError, BaseAIProvider
from app.agents.state import QualificationGraphState


def normalize_input_node(state: QualificationGraphState) -> dict:
    raw_req = state.get("raw_requirement", "")
    # Strip control characters and collapse whitespace while treating content as untrusted data
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", raw_req)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return {
        "normalized_text": cleaned,
        "validation_errors": list(state.get("validation_errors", [])),
        "repair_attempts": state.get("repair_attempts", 0),
        "prompt_version": QUALIFICATION_PROMPT_VERSION,
    }


def make_extract_node(provider: BaseAIProvider):
    def extract_information_node(state: QualificationGraphState) -> dict:
        if not provider.is_configured:
            return {
                "raw_ai_response": None,
                "model_name": f"{provider.provider_name}:{provider.model_name} (unconfigured)",
                "validation_errors": [
                    *state.get("validation_errors", []),
                    f"{provider.provider_name} API key is not configured",
                ],
            }

        user_prompt = build_qualification_user_prompt(
            customer_name=state.get("customer_name", "Prospect"),
            company=state.get("company"),
            source=state.get("source", "Website"),
            requirement=state.get("normalized_text", state.get("raw_requirement", "")),
            budget=state.get("budget"),
            timeline=state.get("timeline"),
            location=state.get("location"),
        )
        try:
            raw = provider.generate_structured_json(QUALIFICATION_SYSTEM_PROMPT, user_prompt)
            return {
                "raw_ai_response": raw,
                "model_name": f"{provider.provider_name}:{provider.model_name}",
            }
        except AIProviderError as exc:
            return {
                "raw_ai_response": None,
                "model_name": f"{provider.provider_name}:{provider.model_name}",
                "validation_errors": [*state.get("validation_errors", []), str(exc)],
            }

    return extract_information_node
