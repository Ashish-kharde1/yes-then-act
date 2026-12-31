"""One turn of the plain agent: chat in, one decision out."""

import json
from collections.abc import Sequence
from importlib.resources import files
from typing import Any

from pydantic import BaseModel

from yes_then_act.core.chat import ChatEvent, Decision, Reply, ToolCall, to_model_message
from yes_then_act.llm.model import Model, ModelAnswer

# tau-bench's standard instructions, word for word: docs/decisions/003-plain-agent-instructions.md
PROMPT = files("yes_then_act.core").joinpath("prompts/plain_agent_v2.md").read_text("utf-8").strip()


class BadAnswerError(ValueError):
    """The model's answer is not one clear reply or one clear tool call."""

    def __init__(self, problem: str, answer: ModelAnswer) -> None:
        super().__init__(problem)
        self.answer = answer


class Step(BaseModel):
    decision: Decision
    answer: ModelAnswer  # what the model really said, with its token count


def decide(
    model: Model, policy: str, tools: Sequence[dict[str, Any]], chat: Sequence[ChatEvent]
) -> Step:
    """Asks the model for the next step. Never runs a tool and never changes the chat."""
    system = {"role": "system", "content": PROMPT.format(policy=policy)}
    answer = model.ask([system, *(to_model_message(event) for event in chat)], tools)
    return Step(decision=read_answer(answer), answer=answer)


def read_answer(answer: ModelAnswer) -> Decision:
    if answer.cut_off:
        raise BadAnswerError(f"The answer was cut off at the token limit: {answer.text!r}", answer)
    if len(answer.tool_calls) > 1:
        names = ", ".join(call.name for call in answer.tool_calls)
        problem = f"Expected one tool call, got {len(answer.tool_calls)}: {names}"
        raise BadAnswerError(problem, answer)
    if answer.tool_calls:
        # Text next to a tool call is dropped. The customer never sees it, and neither does
        # the model later, so the model cannot believe that it already said it.
        call = answer.tool_calls[0]
        try:
            arguments = json.loads(call.arguments)
        except json.JSONDecodeError as error:
            problem = f"The tool input is not valid JSON: {call.arguments!r}"
            raise BadAnswerError(problem, answer) from error
        if not isinstance(arguments, dict):
            problem = f"The tool input is not a list of named values: {call.arguments!r}"
            raise BadAnswerError(problem, answer)
        return ToolCall(id=call.id, name=call.name, arguments=arguments)
    if not answer.text.strip():
        raise BadAnswerError("The answer is empty: no text and no tool call", answer)
    return Reply(text=answer.text)
