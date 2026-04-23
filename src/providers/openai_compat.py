from __future__ import annotations

import os

from openai import OpenAI

from .base import SYSTEM_PROMPT, AIProvider, AnalysisResult


class OpenAICompatProvider(AIProvider):
    """Base for any provider exposing the OpenAI chat completions API shape."""

    base_url: str | None = None
    api_key_env: str = "OPENAI_API_KEY"
    supports_json_mode: bool = True

    def __init__(self, model: str | None = None) -> None:
        super().__init__(model)
        api_key = os.getenv(self.api_key_env)
        if not api_key:
            raise RuntimeError(f"{self.api_key_env} not set")
        self.client = OpenAI(api_key=api_key, base_url=self.base_url)

    def analyze(self, post_text: str, profile_location: str) -> AnalysisResult:
        user_prompt = self.build_user_prompt(post_text, profile_location)
        kwargs: dict = {
            "model": self.model,
            "max_tokens": 400,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        if self.supports_json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        resp = self.client.chat.completions.create(**kwargs)
        text = resp.choices[0].message.content or ""
        return AnalysisResult.from_json_str(text)


class OpenAIProvider(OpenAICompatProvider):
    name = "openai"
    default_model = "gpt-4o-mini"
    api_key_env = "OPENAI_API_KEY"


class GroqProvider(OpenAICompatProvider):
    name = "groq"
    default_model = "llama-3.3-70b-versatile"
    api_key_env = "GROQ_API_KEY"
    base_url = "https://api.groq.com/openai/v1"


class OpenRouterProvider(OpenAICompatProvider):
    name = "openrouter"
    default_model = "anthropic/claude-haiku-4.5"
    api_key_env = "OPENROUTER_API_KEY"
    base_url = "https://openrouter.ai/api/v1"
