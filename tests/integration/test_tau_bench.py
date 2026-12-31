"""Our agent inside the real tau-bench shop, with a fake model and a scripted customer."""

import json
import os
import sys

import pytest

if "TAU2_DATA_DIR" not in os.environ:
    pytest.skip("TAU2_DATA_DIR is not set, see README", allow_module_level=True)

from tau2 import cli
from tau2.agent.llm_agent import AGENT_INSTRUCTION, SYSTEM_PROMPT
from tau2.data_model.message import AssistantMessage, Message, ToolMessage, UserMessage
from tau2.data_model.simulation import SimulationRun, TerminationReason
from tau2.data_model.tasks import Task
from tau2.orchestrator.orchestrator import Orchestrator
from tau2.runner.build import build_agent, build_environment
from tau2.runner.helpers import get_tasks
from tau2.runner.simulation import run_simulation
from tau2.user.user_simulator_base import HalfDuplexUser, UserState

from tests.fakes import FakeModel, calls, says
from yes_then_act.adapters import tau_bench
from yes_then_act.core.decide import PROMPT
from yes_then_act.llm.model import ModelAnswer

ORDER = "#W5272531"
RETURN = {
    "order_id": ORDER,
    "item_ids": ["7228247242", "2698416822", "8098621301", "3320557165"],
    "payment_method_id": "credit_card_6824399",
}


class ScriptedCustomer(HalfDuplexUser[UserState]):
    def __init__(self, script: list[str]) -> None:
        super().__init__()
        self.script = script

    def get_init_state(self, message_history: list[Message] | None = None) -> UserState:
        return UserState(system_messages=[], messages=[])

    def generate_next_message(
        self, message: Message, state: UserState
    ) -> tuple[UserMessage, UserState]:
        return UserMessage(role="user", content=self.script.pop(0), cost=0.0), state


def practice_task(task_id: str) -> Task:
    return get_tasks("retail", task_split_name="train", task_ids=[task_id])[0]


def run(
    monkeypatch: pytest.MonkeyPatch, task: Task, model: FakeModel, customer: list[str]
) -> SimulationRun:
    monkeypatch.setattr(tau_bench, "LiteLLMModel", lambda config: model)
    tau_bench.register()
    shop = build_environment("retail")
    settings = {"temperature": 0, "timeout_seconds": 1, "max_retries": 0}
    agent = build_agent(tau_bench.AGENT_NAME, shop, llm="fake", llm_args=settings, task=task)
    assert isinstance(agent, tau_bench.PlainAgent)
    chat = Orchestrator(
        domain="retail",
        agent=agent,
        user=ScriptedCustomer(customer),
        environment=shop,
        task=task,
        validate_communication=True,
    )
    result = run_simulation(chat)
    assert result.messages
    return result


def messages(result: SimulationRun) -> list[Message]:
    assert result.messages is not None
    return result.messages


def score(result: SimulationRun) -> float:
    assert result.reward_info is not None
    return float(result.reward_info.reward)


def test_solves_a_real_task(monkeypatch: pytest.MonkeyPatch) -> None:
    model = FakeModel(
        [
            calls("get_order_details", json.dumps({"order_id": ORDER}), "c1"),
            says("Shall I return everything except the espresso machine?"),
            calls("return_delivered_order_items", json.dumps(RETURN), "c2"),
            says("Your return is requested."),
        ]
    )
    customer = ["Return all but the coffee machine.", "yes", "###STOP###"]
    result = run(monkeypatch, practice_task("73"), model, customer)

    assert result.termination_reason == TerminationReason.USER_STOP
    assert score(result) == 1.0
    replies = [m for m in messages(result) if isinstance(m, AssistantMessage)][1:]
    assert [m.usage for m in replies] == [{"prompt_tokens": 10, "completion_tokens": 2}] * 4
    # The model saw tau-bench's greeting, the customer, its own call and the real order.
    assert [m["role"] for m in model.questions[1]] == [
        *("system", "assistant", "user", "assistant", "tool")
    ]
    assert json.loads(model.questions[1][-1]["content"])["status"] == "delivered"


def test_doing_nothing_does_not_solve_it(monkeypatch: pytest.MonkeyPatch) -> None:
    result = run(monkeypatch, practice_task("73"), FakeModel([says("Done!")]), ["Hi", "###STOP###"])
    assert score(result) == 0.0


def test_chat_ends_after_the_transfer_is_done(monkeypatch: pytest.MonkeyPatch) -> None:
    model = FakeModel([calls("transfer_to_human_agents", '{"summary": "Wants an undo"}')])
    result = run(monkeypatch, practice_task("50"), model, ["Undo my cancellation!"])

    assert result.termination_reason == TerminationReason.AGENT_STOP
    last = messages(result)[-1]
    assert isinstance(last, ToolMessage)
    assert last.content == "Transfer successful"
    assert score(result) == 1.0


def test_bad_answer_is_an_agent_error_and_not_hidden(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = calls("get_order_details", '{"order_id": ').model_copy(update={"raw": {"id": "r1"}})
    # Task 50 expects no change, so a chat that just ended would wrongly pass.
    result = run(monkeypatch, practice_task("50"), FakeModel([bad]), ["Undo my cancellation!"])

    assert result.termination_reason == TerminationReason.AGENT_ERROR
    assert score(result) == 0.0
    last = messages(result)[-1]
    assert isinstance(last, AssistantMessage)
    assert last.content is not None and "not valid JSON" in last.content
    assert last.raw_data == {"id": "r1"}


def test_instructions_are_the_standard_ones() -> None:
    standard = SYSTEM_PROMPT.format(agent_instruction=AGENT_INSTRUCTION, domain_policy="RULES")
    assert PROMPT.format(policy="RULES") == standard


def test_agent_never_sees_the_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    task = practice_task("73")
    model = FakeModel([says("Hello")])
    run(monkeypatch, task, model, ["Hi", "###STOP###"])
    seen = json.dumps(model.questions)
    assert task.evaluation_criteria is not None and task.evaluation_criteria.actions
    for action in task.evaluation_criteria.actions:
        for item_id in action.arguments["item_ids"]:
            assert item_id not in seen
    assert ORDER not in seen
    assert "except the coffee machine" not in seen  # the customer's secret instructions


def test_agent_does_not_touch_the_task(monkeypatch: pytest.MonkeyPatch) -> None:
    class Untouchable:
        def __getattribute__(self, name: str) -> object:
            raise AssertionError(f"The agent read task.{name}")

    monkeypatch.setattr(tau_bench, "LiteLLMModel", lambda config: FakeModel([ModelAnswer()]))
    settings = {"temperature": 0, "timeout_seconds": 1, "max_retries": 0}
    agent = tau_bench.create_agent([], "rules", "fake", settings, task=Untouchable())
    assert not any(isinstance(value, Untouchable) for value in vars(agent).values())


def test_command_turns_on_the_message_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []
    monkeypatch.setattr(cli, "main", lambda: seen.append(sys.argv))
    monkeypatch.setattr(sys, "argv", ["restored after the test"])
    tau_bench.main(["run", "--agent", "plain_agent"])
    tau_bench.main(["view"])
    assert seen == [
        ["tau2", "run", "--agent", "plain_agent", "--enforce-communication-protocol"],
        ["tau2", "view"],
    ]
