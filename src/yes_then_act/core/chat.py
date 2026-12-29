"""The four things that can happen in a chat, and how a model reads them."""

import json
from typing import Any

from pydantic import BaseModel, ConfigDict


class _Event(BaseModel):
    model_config = ConfigDict(frozen=True)


class CustomerMessage(_Event):
    text: str


class Reply(_Event):
    """The agent speaks to the customer."""

    text: str


class ToolCall(_Event):
    """The agent asks for one tool to be run. Someone else runs it."""

    id: str
    name: str
    arguments: dict[str, Any]


class ToolResult(_Event):
    call_id: str
    text: str


Decision = Reply | ToolCall
ChatEvent = CustomerMessage | Decision | ToolResult


def to_model_message(event: ChatEvent) -> dict[str, Any]:
    """Turns one event into the message format that model servers expect."""
    match event:
        case CustomerMessage():
            return {"role": "user", "content": event.text}
        case Reply():
            return {"role": "assistant", "content": event.text}
        case ToolCall():
            function = {"name": event.name, "arguments": json.dumps(event.arguments)}
            call = {"id": event.id, "type": "function", "function": function}
            return {"role": "assistant", "content": None, "tool_calls": [call]}
        case ToolResult():
            return {"role": "tool", "tool_call_id": event.call_id, "content": event.text}
