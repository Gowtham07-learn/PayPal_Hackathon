from __future__ import annotations

from app.core.config import Settings, get_settings
from app.integrations.ai.base import AIProvider
from app.integrations.ai.fixture_provider import FixtureAIProvider
from app.integrations.ai.gemini_provider import GeminiAIProvider
from app.integrations.ai.groq_provider import GroqAIProvider


def get_ai_provider(use_ai: bool = True, settings: Settings | None = None) -> AIProvider:
    """
    Resolve configured AI provider transparently.
    If use_ai is False or no live provider API key is configured, returns FixtureAIProvider
    with execution_mode='FIXTURE'. Never misrepresents fixture mode as live AI.
    """
    cfg = settings or get_settings()
    if not use_ai:
        return FixtureAIProvider()

    selected = cfg.effective_ai_provider
    if selected == "gemini" and cfg.gemini_api_key.strip():
        return GeminiAIProvider(
            api_key=cfg.gemini_api_key,
            model_name=cfg.gemini_model,
            timeout=cfg.ai_timeout_seconds,
        )
    if selected == "groq" and cfg.groq_api_key.strip():
        return GroqAIProvider(
            api_key=cfg.groq_api_key,
            model_name=cfg.groq_model,
            timeout=cfg.ai_timeout_seconds,
        )
    return FixtureAIProvider()
