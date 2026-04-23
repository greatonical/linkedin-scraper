from __future__ import annotations

import os

from anthropic import Anthropic

from .base import SYSTEM_PROMPT, AIProvider, AnalysisResult


class ClaudeProvider(AIProvider):
    name = "claude"
    default_model = "claude-haiku-4-5-20251001"

    def __init__(self, model: str | None = None) -> None:
        super().__init__(model)
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set")
        self.client = Anthropic(api_key=api_key)

    def analyze(self, post_text: str, profile_location: str) -> AnalysisResult:
        user_prompt = self.build_user_prompt(post_text, profile_location)
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=400,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )
        text = "".join(
            block.text for block in resp.content if getattr(block, "type", "") == "text"
        )
        return AnalysisResult.from_json_str(text)
