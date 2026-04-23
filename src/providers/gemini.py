from __future__ import annotations

import os

from google import genai
from google.genai import types

from .base import SYSTEM_PROMPT, AIProvider, AnalysisResult


class GeminiProvider(AIProvider):
    name = "gemini"
    default_model = "gemini-2.0-flash"

    def __init__(self, model: str | None = None) -> None:
        super().__init__(model)
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY not set")
        self.client = genai.Client(api_key=api_key)

    def analyze(self, post_text: str, profile_location: str) -> AnalysisResult:
        user_prompt = self.build_user_prompt(post_text, profile_location)
        resp = self.client.models.generate_content(
            model=self.model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                max_output_tokens=400,
            ),
        )
        return AnalysisResult.from_json_str(resp.text or "")
