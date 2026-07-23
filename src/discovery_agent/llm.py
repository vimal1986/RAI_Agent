import json
import re
from typing import Any

from langchain_core.tools import BaseTool

from deepagents import create_deep_agent
from langchain.chat_models import init_chat_model

from .config import Provider, Settings


class LLMGateway:
    """Provider-neutral model access. Deep Agents supplies the bounded agent harness."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def available_providers(self) -> dict[str, bool]:
        return {
            provider: self.settings.provider_available(provider)  # type: ignore[arg-type]
            for provider in ("groq", "openai", "gemini", "demo")
        }

    def _model(self, provider: Provider):
        if provider == "groq":
            return init_chat_model(
                f"groq:{self.settings.groq_model}", api_key=self.settings.groq_api_key
            )
        if provider == "openai":
            return init_chat_model(
                f"openai:{self.settings.openai_model}", api_key=self.settings.openai_api_key
            )
        if provider == "gemini":
            return init_chat_model(
                f"google_genai:{self.settings.gemini_model}", api_key=self.settings.google_api_key
            )
        raise ValueError("The demo provider does not construct a remote model")

    def model(self, provider: Provider):
        """Return the configured chat model for composing higher-level agent runtimes."""

        return self._model(provider)

    async def ask(
        self,
        provider: Provider,
        system_prompt: str,
        prompt: str,
        tools: list[BaseTool] | None = None,
    ) -> str:
        if provider == "demo" or not self.settings.provider_available(provider):
            raise RuntimeError(
                f"Provider '{provider}' has no configured API key. "
                "Choose demo mode or configure the matching key."
            )
        agent = create_deep_agent(
            model=self._model(provider), system_prompt=system_prompt, tools=tools or []
        )
        result = await agent.ainvoke({"messages": [{"role": "user", "content": prompt}]})
        content = result["messages"][-1].content
        if isinstance(content, str):
            return content
        return "\n".join(
            block.get("text", "") for block in content if isinstance(block, dict)
        )


def extract_json(text: str) -> dict[str, Any]:
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text[text.find("{") : text.rfind("}") + 1]
    return json.loads(candidate)
