
from app.agents.nodes.qualify import make_validate_node
from app.agents.providers.base import BaseAIProvider
from app.agents.state import QualificationGraphState


class MockProvider(BaseAIProvider):
    provider_name = "mock"
    model_name = "repair-test"

    def __init__(self):
        self.call_count = 0

    @property
    def is_configured(self):
        return True

    def generate_text(self, system_prompt, user_prompt):
        return "Mock response for testing."

    def generate_structured_json(self, system_prompt, user_prompt):
        self.call_count += 1

        # This is the repair response.
        return """
        {
            "category": "hot",
            "score": 85,
            "confidence": 0.95,
            "requirement": "AI customer support chatbot",
            "budget": "$20000",
            "timeline": "Within eight weeks",
            "decision_maker": false,
            "reason": "Clear requirement, defined budget and concrete timeline.",
            "signals": ["Clear use case", "Defined budget"],
            "missing_information": ["Final decision maker"],
            "recommended_action": "Arrange a technical discovery call.",
            "human_review_required": false,
            "human_review_reason": null,
            "is_complaint": false,
            "requests_human": false,
            "contains_sensitive_or_legal": false
        }
        """


provider = MockProvider()


state: QualificationGraphState = {
    "raw_ai_response": '{"category": "hot", "score": ',
    "repair_attempts": 0,
    "validation_errors": [],
    "normalized_text": "We need an AI customer support chatbot.",
    "budget": "$20000",
    "timeline": "Within eight weeks",
}

node = make_validate_node(provider)
result = node(state)

print("PROVIDER CALL COUNT:", provider.call_count)
print("REPAIR ATTEMPTS:", result.get("repair_attempts"))
print("VALIDATION ERRORS:", result.get("validation_errors"))
print("STRUCTURED OUTPUT:", result.get("structured_output"))
print("MISSING CRITICAL INFO:", result.get("missing_critical_info"))

assert provider.call_count == 1
assert result["repair_attempts"] == 1
assert result["structured_output"]["category"] == "hot"
assert result["structured_output"]["score"] == 85
assert len(result["validation_errors"]) == 1

print("\nTEST PASSED: Malformed JSON was repaired successfully.")
