from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.agents.providers.base import AIProviderError, BaseAIProvider


class OpenAIProvider(BaseAIProvider):
    provider_name = "openai"

    def __init__(self, api_key: str | None, model_name: str = "gpt-4o-mini") -> None:
        self._api_key = api_key
        self.model_name = model_name

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key and self._api_key.strip())

    def _client(self) -> ChatOpenAI:
        if not self.is_configured:
            raise AIProviderError("OPENAI_API_KEY is not configured")
        return ChatOpenAI(
            api_key=self._api_key,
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
            return str(resp.content)
        except Exception as exc:
            raise AIProviderError(f"OpenAI request failed: {exc}") from exc

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        try:
            llm = self._client()
            resp = llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
            return str(resp.content).strip()
        except Exception as exc:
            raise AIProviderError(f"OpenAI draft generation failed: {exc}") from exc
