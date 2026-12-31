"""Lets our agent take the tau-bench exam. Use it like the tau2 command:

python -m yes_then_act.adapters.tau_bench run --agent plain_agent ...
"""

import sys
from collections.abc import Sequence
from typing import Any

from tau2 import cli
from tau2.agent.base_agent import HalfDuplexAgent
from tau2.data_model import message as tau2
from tau2.environment.tool import Tool
from tau2.registry import registry

from yes_then_act.core.chat import ChatEvent, CustomerMessage, Reply, ToolCall, ToolResult
from yes_then_act.core.decide import BadAnswerError, decide
from yes_then_act.llm.client import LiteLLMModel, ModelConfig
from yes_then_act.llm.model import Model, ModelAnswer

AGENT_NAME = "plain_agent"


class PlainAgent(HalfDuplexAgent[list[ChatEvent]]):
    # tau-bench runs this tool and then ends the chat. Without it, the customer may keep
    # arguing after the transfer until the message limit.
    additional_stop_tool_names = frozenset({"transfer_to_human_agents"})

    def __init__(self, tools: list[Tool], domain_policy: str, model: Model) -> None:
        super().__init__(tools=tools, domain_policy=domain_policy)
        self.model = model

    def get_init_state(self, message_history: list[tau2.Message] | None = None) -> list[ChatEvent]:
        return [from_tau2(message) for message in message_history or []]

    def generate_next_message(
        self, message: tau2.Message, state: list[ChatEvent]
    ) -> tuple[tau2.AssistantMessage, list[ChatEvent]]:
        chat = [*state, from_tau2(message)]
        schemas = [tool.openai_schema for tool in self.tools]
        try:
            step = decide(self.model, self.domain_policy, schemas, chat)
        except BadAnswerError as error:
            return bad_answer_message(error), chat
        return to_tau2(step.decision, step.answer), [*chat, step.decision]


def from_tau2(message: tau2.Message) -> ChatEvent:
    match message:
        case tau2.UserMessage(content=str(text), tool_calls=None):
            return CustomerMessage(text=text)
        case tau2.AssistantMessage(content=str(text), tool_calls=None):
            return Reply(text=text)
        case tau2.ToolMessage(id=call_id, content=text):
            return ToolResult(call_id=call_id, text=text or "")
    raise TypeError(f"The agent cannot read this tau-bench message: {message!r}")


def to_tau2(decision: Reply | ToolCall, answer: ModelAnswer) -> tau2.AssistantMessage:
    if isinstance(decision, Reply):
        return _message(answer, content=decision.text)
    call = tau2.ToolCall(
        id=decision.id, name=decision.name, arguments=decision.arguments, requestor="assistant"
    )
    return _message(answer, tool_calls=[call])


def bad_answer_message(error: BadAnswerError) -> tau2.AssistantMessage:
    """Makes tau-bench end the chat as "agent_error", with score 0 and the chat saved.

    Raising the error would hide it: tau-bench starts the task again and then reports an
    infrastructure problem. Text together with a list of calls breaks its message rules, which
    is its own way to report an agent mistake. main() turns those rules on.
    """
    return _message(error.answer, content=f"BadAnswerError: {error}", tool_calls=[])


def _message(
    answer: ModelAnswer, content: str | None = None, tool_calls: list[tau2.ToolCall] | None = None
) -> tau2.AssistantMessage:
    return tau2.AssistantMessage(
        role="assistant",
        content=content,
        tool_calls=tool_calls,
        cost=0.0,  # free models only
        usage={"prompt_tokens": answer.tokens_in, "completion_tokens": answer.tokens_out},
        raw_data=answer.raw,
    )


def create_agent(
    tools: list[Tool],
    domain_policy: str,
    llm: str,
    llm_args: dict[str, Any],
    **_ignored: object,  # tau-bench also sends the task, which holds the exam answers
) -> PlainAgent:
    return PlainAgent(tools, domain_policy, LiteLLMModel(ModelConfig(name=llm, **llm_args)))


def register() -> None:
    if registry.get_agent_factory(AGENT_NAME) is None:
        registry.register_agent_factory(create_agent, AGENT_NAME)


def main(arguments: Sequence[str]) -> None:
    register()
    rules = ["--enforce-communication-protocol"] if arguments[:1] == ["run"] else []
    sys.argv = ["tau2", *arguments, *rules]
    cli.main()  # type: ignore[no-untyped-call]


if __name__ == "__main__":
    main(sys.argv[1:])
