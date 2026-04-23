from __future__ import annotations

from .base import AIProvider
from .claude import ClaudeProvider
from .gemini import GeminiProvider
from .openai_compat import GroqProvider, OpenAIProvider, OpenRouterProvider

_REGISTRY: dict[str, type[AIProvider]] = {
    "claude": ClaudeProvider,
    "openai": OpenAIProvider,
    "groq": GroqProvider,
    "openrouter": OpenRouterProvider,
    "gemini": GeminiProvider,
}


def get_provider(name: str, model: str | None = None) -> AIProvider:
    key = name.lower().strip()
    if key not in _REGISTRY:
        raise ValueError(
            f"Unknown AI provider '{name}'. Available: {sorted(_REGISTRY)}"
        )
    return _REGISTRY[key](model=model)
