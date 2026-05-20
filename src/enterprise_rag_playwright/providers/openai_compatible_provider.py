from __future__ import annotations

import json
from typing import Any, Iterable, List

from enterprise_rag_playwright.config import Settings
from enterprise_rag_playwright.providers.base import LLMProvider
from enterprise_rag_playwright.utils.json_utils import robust_json_loads


class OpenAICompatibleChatProvider(LLMProvider):
    """OpenAI-compatible chat provider for DeepSeek and similar gateways.

    DeepSeek chat is OpenAI-compatible for chat completions, but does not normally act as the
    framework embedding provider. Pair it with EMBEDDING_PROVIDER=openai, azure_openai, bedrock_cohere,
    or local_hash.
    """

    def __init__(self, settings: Settings, provider_mode: str = "deepseek"):
        self.settings = settings
        self.provider_mode = provider_mode
        try:
            from openai import OpenAI
        except Exception as exc:
            raise ImportError("The openai package is required for DeepSeek/OpenAI-compatible providers. Install dependencies with pip install -r requirements.txt") from exc

        if provider_mode == "deepseek":
            if not settings.deepseek_api_key:
                raise ValueError("DEEPSEEK_API_KEY is required when LLM_PROVIDER=deepseek")
            self.client = OpenAI(api_key=settings.deepseek_api_key, base_url=settings.deepseek_base_url)
            self.model = settings.deepseek_model
        else:
            raise ValueError(f"Unsupported OpenAI-compatible provider: {provider_mode}")

    def complete_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
        )
        return (response.choices[0].message.content or "").strip()

    def complete_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> Any:
        strict = system_prompt.strip() + "\n\nReturn valid JSON only. Do not add markdown fences or commentary."
        return robust_json_loads(self.complete_text(strict, user_prompt, temperature=temperature))

    def embed_texts(self, texts: Iterable[str]) -> List[List[float]]:
        raise NotImplementedError(
            "OpenAICompatibleChatProvider does not provide embeddings. Set EMBEDDING_PROVIDER=openai, azure_openai, bedrock_cohere, or local_hash."
        )
