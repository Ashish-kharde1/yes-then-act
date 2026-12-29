"""A full small chat with no real model. Run with -s to read it:

uv run pytest tests/unit/test_agent_loop.py -s
"""

import json
from typing import Any

from tests.fakes import FakeModel, calls, says
from yes_then_act.core.chat import ChatEvent, CustomerMessage, Reply, ToolCall, ToolResult
from yes_then_act.core.decide import decide
from yes_then_act.llm.model import Model


class FakeShop:
    """Owns the orders and runs the tools. The agent can only ask it."""

    def __init__(self) -> None:
        self.orders = {"#W1": {"item": "kettle", "status": "pending"}}

    def run(self, call: ToolCall) -> str:
        order = self.orders[call.arguments["order_id"]]
        if call.name == "cancel_order":
            order["status"] = "cancelled"
        return json.dumps(order)


def run_chat(model: Model, shop: FakeShop, customer: list[str]) -> list[ChatEvent]:
    """The agent loop. In real runs, tau-bench or the live demo plays this part."""
    chat: list[ChatEvent] = []
    for text in customer:
        chat.append(CustomerMessage(text=text))
        while True:
            decision = decide(model, "Only pending orders can be cancelled.", [], chat).decision
            chat.append(decision)
            if isinstance(decision, Reply):
                break  # now it is the customer's turn
            chat.append(ToolResult(call_id=decision.id, text=shop.run(decision)))
    return chat


def show(event: ChatEvent) -> str:
    match event:
        case CustomerMessage():
            return f"Customer: {event.text}"
        case Reply():
            return f"Agent:    {event.text}"
        case ToolCall():
            return f"Agent:    -> {event.name}({event.arguments})"
        case ToolResult():
            return f"Shop:     {event.text}"


def test_agent_looks_asks_then_cancels() -> None:
    model = FakeModel(
        [
            calls("get_order", '{"order_id": "#W1"}', "c1"),
            says("Order #W1 is a kettle. Shall I cancel it? Please say yes."),
            calls("cancel_order", '{"order_id": "#W1"}', "c2"),
            says("Done. Order #W1 is cancelled."),
        ]
    )
    shop = FakeShop()
    chat = run_chat(model, shop, ["Cancel my order #W1", "yes"])
    print("", *map(show, chat), sep="\n")

    assert shop.orders["#W1"]["status"] == "cancelled"
    assert [type(event) for event in chat] == [
        *(CustomerMessage, ToolCall, ToolResult, Reply),
        *(CustomerMessage, ToolCall, ToolResult, Reply),
    ]
    # Each question holds the whole chat so far, so the model sees every tool result.
    assert [len(question) for question in model.questions] == [2, 4, 6, 8]
    last_seen: dict[str, Any] = model.questions[-1][-1]
    assert last_seen["role"] == "tool"
    assert json.loads(last_seen["content"])["status"] == "cancelled"


def test_deciding_alone_changes_nothing_in_the_shop() -> None:
    shop = FakeShop()
    model = FakeModel([calls("cancel_order", '{"order_id": "#W1"}')])
    decide(model, "", [], [CustomerMessage(text="Cancel #W1")])
    assert shop.orders["#W1"]["status"] == "pending"
