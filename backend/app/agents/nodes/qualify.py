from app.agents.prompts.qualification_prompts import QUALIFICATION_SYSTEM_PROMPT
from app.agents.providers.base import AIProviderError, BaseAIProvider
from app.agents.state import QualificationGraphState
from app.agents.validators.qualification_validator import (
    build_safe_fallback_qualification,
    validate_qualification_payload,
)


def make_validate_node(provider: BaseAIProvider):
    def validate_and_qualify_node(state: QualificationGraphState) -> dict:
        errors = list(state.get("validation_errors", []))
        raw = state.get("raw_ai_response")
        repairs = int(state.get("repair_attempts", 0))

        if raw:
            parsed, err = validate_qualification_payload(raw)
            if parsed is not None:
                missing = len(parsed.missing_information) > 0 and (
                    not parsed.budget or not parsed.timeline
                )
                return {
                    "structured_output": parsed.model_dump(),
                    "validation_errors": errors,
                    "missing_critical_info": missing,
                }

            errors.append(f"Initial validation failed: {err}")
            # Bounded single repair attempt
            if repairs < 1 and provider.is_configured:
                repairs += 1
                repair_prompt = (
                    "Your previous JSON output failed schema validation with error:\n"
                    f"{err}\n\n"
                    "Return ONLY valid JSON matching the exact schema."
                )
                try:
                    repaired_raw = provider.generate_structured_json(
                        QUALIFICATION_SYSTEM_PROMPT, repair_prompt
                    )
                    parsed_repaired, err2 = validate_qualification_payload(repaired_raw)
                    if parsed_repaired is not None:
                        missing = len(parsed_repaired.missing_information) > 0 and (
                            not parsed_repaired.budget or not parsed_repaired.timeline
                        )
                        return {
                            "structured_output": parsed_repaired.model_dump(),
                            "validation_errors": errors,
                            "repair_attempts": repairs,
                            "missing_critical_info": missing,
                        }
                    errors.append(f"Repair validation failed: {err2}")
                except AIProviderError as exc:
                    errors.append(f"Repair provider call failed: {exc}")

        fallback = build_safe_fallback_qualification(
            requirement=state.get("normalized_text", state.get("raw_requirement", "")),
            budget=state.get("budget"),
            timeline=state.get("timeline"),
            error_note="; ".join(errors) if errors else None,
        )
        return {
            "structured_output": fallback.model_dump(),
            "validation_errors": errors,
            "repair_attempts": repairs,
            "missing_critical_info": len(fallback.missing_information) > 0,
        }

    return validate_and_qualify_node
