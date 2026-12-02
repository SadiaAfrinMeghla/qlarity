"""A fake provider for tests: returns a prepared answer and never calls the internet."""

from typing import Any

from .base import AIError, AIProvider


class FakeProvider(AIProvider):
    name = "fake"

    def __init__(
        self,
        answer: dict[str, Any] | None = None,
        error: AIError | None = None,
        answers: list[dict[str, Any]] | None = None,
    ):
        self.answer = answer if answer is not None else {}
        self.error = error
        self.answers = list(answers or [])  # one answer per call, in order; after the last, `answer` is used
        self.calls: list[dict[str, Any]] = []  # what was asked, so tests can check it

    def generate_json(self, instructions: str, content: str, schema: dict[str, Any]) -> dict[str, Any]:
        self.calls.append({"instructions": instructions, "content": content, "schema": schema})
        if self.error is not None:
            raise self.error
        if self.answers:
            return self.answers.pop(0)
        return self.answer
