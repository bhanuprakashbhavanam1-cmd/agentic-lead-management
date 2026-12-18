
from app.agents.nodes.qualify import make_validate_node
from app.agents.providers.base import BaseAIProvider
from app.agents.state import QualificationGraphState


class AlwaysInvalidProvider(BaseAIProvider):
    provider_name = "mock"
    model_name = "fallback-test"

    def __init__(self):
        self.call_count = 0

    @property
    def is_configured(self):
        return True

    def generate_structured_json(self, system_prompt, user_prompt):
        self.call_count += 1
        return '{"category": "hot", "score": '

    def generate_text(self, system_prompt, user_prompt):
        return "Mock response."


provider = AlwaysInvalidProvider()

state: QualificationGraphState = {
    "raw_ai_response": '{"category": "hot", "score": ',
    "repair_attempts": 0,
    "validation_errors": [],
    "normalized_text": "We need an AI-powered CRM solution.",
    "budget": None,
    "timeline": None,
}

node = make_validate_node(provider)
result = node(state)

output = result["structured_output"]

print("PROVIDER CALL COUNT:", provider.call_count)
print("REPAIR ATTEMPTS:", result["repair_attempts"])
print("VALIDATION ERRORS:", result["validation_errors"])
print("FALLBACK CATEGORY:", output["category"])
print("FALLBACK SCORE:", output["score"])
print("FALLBACK CONFIDENCE:", output["confidence"])
print("HUMAN REVIEW REQUIRED:", output["human_review_required"])
print("HUMAN REVIEW REASON:", output["human_review_reason"])
print("MISSING INFORMATION:", output["missing_information"])

assert provider.call_count == 1
assert result["repair_attempts"] == 1
assert len(result["validation_errors"]) == 2
assert output["category"] == "warm"
assert output["score"] == 60
assert output["confidence"] == 0.62
assert output["human_review_required"] is True
assert result["missing_critical_info"] is True

print("\nTEST PASSED: Safe fallback activated after repair failure.")
