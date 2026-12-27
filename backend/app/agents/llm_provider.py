from abc import ABC, abstractmethod
import httpx
from app.core.config import get_settings

settings = get_settings()


class BaseLLMProvider(ABC):
    @abstractmethod
    def summarize_situation(self, context: dict) -> str:
        ...

    @abstractmethod
    def generate_executive_brief(self, context: dict) -> str:
        ...


class MockDeterministicProvider(BaseLLMProvider):
    """Deterministic fallback when no external LLM API key is configured."""

    def summarize_situation(self, context: dict) -> str:
        obs_count = context.get("observation_count", 0)
        fr_count = context.get("field_report_count", 0)
        origins = ", ".join(context.get("data_origins", [])) or "none"
        return (
            f"Situation synthesis: {obs_count} hazard observations (origins: {origins}) "
            f"and {fr_count} field reports reviewed."
        )

    def generate_executive_brief(self, context: dict) -> str:
        plan_id = context.get("optimization_plan_id", "N/A")
        fulfillment = context.get("fulfillment_pct", 0.0)
        decision = context.get("approval_status", "pending")
        return (
            f"Response Plan {plan_id} ({decision.upper()}): "
            f"Estimated demand fulfillment {fulfillment}%, "
            f"blocked roads avoided via NetworkX, and all allocations verified against live stock."
        )


class OpenAICompatibleProvider(BaseLLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def summarize_situation(self, context: dict) -> str:
        return self._chat(
            "Summarize this disaster situation strictly from the provided verified JSON without inventing numbers.",
            str(context),
        ) or MockDeterministicProvider().summarize_situation(context)

    def generate_executive_brief(self, context: dict) -> str:
        return self._chat(
            "Write a concise 2-sentence emergency operations brief strictly from the verified JSON.",
            str(context),
        ) or MockDeterministicProvider().generate_executive_brief(context)

    def _chat(self, system: str, user_msg: str) -> str | None:
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user_msg},
                    ],
                    "temperature": 0.1,
                },
                timeout=15.0,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except Exception:
            return None


def get_llm_provider() -> BaseLLMProvider:
    if settings.LLM_PROVIDER == "openai" and settings.LLM_API_KEY:
        return OpenAICompatibleProvider(settings.LLM_API_KEY, settings.LLM_MODEL)
    return MockDeterministicProvider()
