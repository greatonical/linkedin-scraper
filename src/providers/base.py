from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You analyze LinkedIn posts to detect real hiring opportunities and infer geography. "
    "Always respond with a single JSON object matching the requested schema. "
    "Do not include any prose outside the JSON."
)

USER_PROMPT_TEMPLATE = """Analyze this LinkedIn post.

Return JSON with exactly these fields:
{{
  "is_hiring": boolean,       // true ONLY if this is a genuine hiring post for a real role
  "country": string | null,   // most likely country the job is targeting; null if unclear
  "target_location_specified": boolean,  // true if the post explicitly states a target hiring region
  "work_mode": "remote" | "hybrid" | "onsite" | "unknown",
                              // "remote" if the post says remote/WFH/work from anywhere/distributed;
                              // "hybrid" if it mentions hybrid or some-days-in-office;
                              // "onsite" if it specifies an office location without remote option;
                              // "unknown" if not stated
  "confidence": number        // 0.0 to 1.0, your confidence in country
}}

Profile location signal (may be empty): "{profile_location}"

Post text:
\"\"\"
{post_text}
\"\"\"
"""


@dataclass
class AnalysisResult:
    is_hiring: bool
    country: str | None
    target_location_specified: bool
    confidence: float
    work_mode: str = "unknown"  # remote | hybrid | onsite | unknown
    raw: str = ""

    @classmethod
    def from_json_str(cls, text: str) -> "AnalysisResult":
        data = _extract_json(text)
        mode = str(data.get("work_mode", "unknown")).strip().lower()
        if mode not in {"remote", "hybrid", "onsite", "unknown"}:
            mode = "unknown"
        return cls(
            is_hiring=bool(data.get("is_hiring", False)),
            country=(data.get("country") or None),
            target_location_specified=bool(data.get("target_location_specified", False)),
            confidence=float(data.get("confidence", 0.0)),
            work_mode=mode,
            raw=text,
        )


def _extract_json(text: str) -> dict:
    text = text.strip()
    # Strip common markdown fences
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    # Try direct parse, then grab first {...} block
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            log.warning("Could not parse JSON from model output: %s", text[:200])
            return {}
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            log.warning("Bad JSON from model: %s", text[:200])
            return {}


class AIProvider(ABC):
    name: str = "base"
    default_model: str = ""

    def __init__(self, model: str | None = None) -> None:
        self.model = model or self.default_model

    def build_user_prompt(self, post_text: str, profile_location: str) -> str:
        return USER_PROMPT_TEMPLATE.format(
            profile_location=profile_location or "unknown",
            post_text=post_text[:3000],
        )

    @abstractmethod
    def analyze(self, post_text: str, profile_location: str) -> AnalysisResult:
        ...
