"""One turn of the plain agent: chat in, one decision out."""

import json
from collections.abc import Sequence
from importlib.resources import files
from typing import Any

from pydantic import BaseModel

from yes_then_act.core.chat import ChatEvent, Decision, Reply, ToolCall, to_model_message
from yes_then_act.llm.model import Model, ModelAnswer

PROMPT = files("yes_then_act.core").joinpath("prompts/plain_agent_v1.md").read_text("utf-8")


class BadAnswerError(ValueError):
    """The model's answer is not one clear reply or one clear tool call."""


class Step(BaseModel):
    decision: Decision
    tokens_in: int
    tokens_out: int


def decide(
    model: Model, policy: str, tools: Sequence[dict[str, Any]], chat: Sequence[ChatEvent]
) -> Step:
    """Asks the model for the next step. Never runs a tool and never changes the chat."""
    system = {"role": "system", "content": PROMPT.format(policy=policy)}
    answer = model.ask([system, *(to_model_message(event) for event in chat)], tools)
    return Step(
        decision=read_answer(answer), tokens_in=answer.tokens_in, tokens_out=answer.tokens_out
    )


def read_answer(answer: ModelAnswer) -> Decision:
    if answer.cut_off:
        raise BadAnswerError(f"The answer was cut off at the token limit: {answer.text!r}")
    if len(answer.tool_calls) > 1:
        names = ", ".join(call.name for call in answer.tool_calls)
        raise BadAnswerError(f"Expected one tool call, got {len(answer.tool_calls)}: {names}")
    if answer.tool_calls:
        # Text next to a tool call is dropped. The customer never sees it, and neither does
        # the model later, so the model cannot believe that it already said it.
        call = answer.tool_calls[0]
        return ToolCall(id=call.id, name=call.name, arguments=_read_arguments(call.arguments))
    if not answer.text.strip():
        raise BadAnswerError("The answer is empty: no text and no tool call")
    return Reply(text=answer.text)


def _read_arguments(text: str) -> dict[str, Any]:
    try:
        arguments = json.loads(text)
    except json.JSONDecodeError as error:
        raise BadAnswerError(f"The tool input is not valid JSON: {text!r}") from error
    if not isinstance(arguments, dict):
        raise BadAnswerError(f"The tool input is not a list of named values: {text!r}")
    return arguments
