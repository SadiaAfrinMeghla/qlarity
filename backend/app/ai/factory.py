"""Pick the AI provider named in the settings."""

from ..core.config import get_ai_settings
from .base import AINotConfiguredError, AIProvider
from .gemini import GeminiProvider


def get_provider(timeout: float | None = None) -> AIProvider:
    """Build the provider from the settings. `timeout` shortens the wait for quick calls."""
    settings = get_ai_settings()
    if settings.provider == "gemini":
        if timeout is None:
            return GeminiProvider(settings.gemini_api_key, settings.gemini_model)
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model, timeout=timeout)
    raise AINotConfiguredError(f'Unknown AI provider "{settings.provider}". Use AI_PROVIDER=gemini in the .env file.')
