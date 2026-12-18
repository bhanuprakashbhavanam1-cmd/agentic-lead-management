from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.agents.providers.base import AIProviderError, BaseAIProvider


def _extract_message_text(content: Any) -> str:
    """Normalize LangChain Gemini AIMessage content (string or multimodal content blocks) to text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "thinking":
                    continue
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "\n".join(parts)
    return str(content)


class GeminiProvider(BaseAIProvider):
    provider_name = "gemini"

    def __init__(
        self,
        api_key: str | None,
        model_name: str = "gemini-flash-lite-latest",
        project_id: str | None = None,
    ) -> None:
        self._api_key = api_key
        self.model_name = model_name
        self.project_id = project_id

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key and self._api_key.strip())

    def _client(self) -> ChatGoogleGenerativeAI:
        if not self.is_configured:
            raise AIProviderError("GEMINI_API_KEY is not configured")
        return ChatGoogleGenerativeAI(
            google_api_key=self._api_key,
            model=self.model_name,
            temperature=0.1,
            timeout=20,
            max_retries=1,
        )

    def generate_structured_json(self, system_prompt: str, user_prompt: str) -> str:
        try:
            llm = self._client()
            resp = llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
            return _extract_message_text(resp.content)
        except Exception as exc:
            raise AIProviderError(f"Gemini request failed: {exc}") from exc

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        try:
            llm = self._client()
            resp = llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
            return _extract_message_text(resp.content).strip()
        except Exception as exc:
            raise AIProviderError(f"Gemini draft generation failed: {exc}") from exc
