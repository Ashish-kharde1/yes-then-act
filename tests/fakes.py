from collections.abc import Iterable, Sequence
from typing import Any

from yes_then_act.llm.model import ModelAnswer, RawToolCall


class FakeModel:
    """An actor with a script: gives the prepared answers in order and remembers each question."""

    def __init__(self, script: Iterable[ModelAnswer]) -> None:
        self.script = list(script)
        self.questions: list[list[dict[str, Any]]] = []

    def ask(
        self, messages: Sequence[dict[str, Any]], tools: Sequence[dict[str, Any]]
    ) -> ModelAnswer:
        self.questions.append(list(messages))
        return self.script.pop(0)


def says(text: str) -> ModelAnswer:
    return ModelAnswer(text=text, tokens_in=10, tokens_out=2)


def calls(name: str, arguments: str, call_id: str = "c1") -> ModelAnswer:
    call = RawToolCall(id=call_id, name=name, arguments=arguments)
    return ModelAnswer(tool_calls=[call], tokens_in=10, tokens_out=2)
