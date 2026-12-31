"""What a model gives back. Kept apart from the client, because LiteLLM is slow to import."""

from collections.abc import Sequence
from typing import Any, Protocol

from pydantic import BaseModel


class RawToolCall(BaseModel):
    id: str
    name: str
    arguments: str  # JSON text, exactly as the model wrote it


class ModelAnswer(BaseModel):
    text: str = ""
    tool_calls: list[RawToolCall] = []
    cut_off: bool = False  # the model hit its token limit in the middle of the answer
    tokens_in: int = 0
    tokens_out: int = 0
    raw: dict[str, Any] = {}  # everything the server sent, saved for reading failed chats


class Model(Protocol):
    """Anything that can answer a chat: the real client below, or a fake one in tests."""

    def ask(
        self, messages: Sequence[dict[str, Any]], tools: Sequence[dict[str, Any]]
    ) -> ModelAnswer: ...
