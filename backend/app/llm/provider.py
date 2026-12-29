from __future__ import annotations

from app.core.config import Settings, get_settings
from app.llm.groq_provider import GroqProvider


def get_llm_provider(settings: Settings | None = None) -> GroqProvider:
    """Factory returning the configured LLM provider instance."""
    return GroqProvider(settings or get_settings())
