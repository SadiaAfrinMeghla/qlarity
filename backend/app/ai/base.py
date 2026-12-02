"""The contract every AI model provider must follow, and the errors it may raise."""

from abc import ABC, abstractmethod
from typing import Any


class AIError(Exception):
    """Something went wrong with the AI. str(error) is safe to show to the user: it never contains a key."""


class AINotConfiguredError(AIError):
    """No usable provider, key or model is set."""


class AIAuthError(AIError):
    """The provider rejected the API key."""


class AIRateLimitError(AIError):
    """Too many requests, or the free quota is used up."""


class AIUnavailableError(AIError):
    """The provider could not be reached, timed out or had a server error."""


class AIBadResponseError(AIError):
    """The provider answered, but not with the JSON we asked for."""


class AIProvider(ABC):
    """One AI model service, such as Gemini, Groq or Ollama."""

    name: str = "unknown"

    @abstractmethod
    def generate_json(self, instructions: str, content: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Ask the model a question and return its answer as a dict that matches `schema`.

        instructions: what the model should do (the agent's role and rules)
        content:      the material to work on (for example, the requirement text)
        schema:       a JSON Schema describing the shape of the answer
        Raises an AIError subclass on any failure.
        """
