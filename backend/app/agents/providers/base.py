from abc import ABC, abstractmethod


class AIProviderError(Exception):
    pass


class BaseAIProvider(ABC):
    provider_name: str = "base"
    model_name: str = "unknown"

    @property
    def is_configured(self) -> bool:
        return True

    @abstractmethod
    def generate_structured_json(self, system_prompt: str, user_prompt: str) -> str:
        """Return a raw JSON string conforming to AIQualificationStructured."""

    @abstractmethod
    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        """Return plain text for a suggested draft response."""
