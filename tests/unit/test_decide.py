import pytest

from tests.fakes import FakeModel, calls, says
from yes_then_act.core.chat import ChatEvent, CustomerMessage, Reply, ToolCall, ToolResult
from yes_then_act.core.decide import BadAnswerError, decide, read_answer
from yes_then_act.llm.model import ModelAnswer


def test_text_becomes_a_reply() -> None:
    assert read_answer(says("What is your email?")) == Reply(text="What is your email?")


def test_tool_call_is_read() -> None:
    assert read_answer(calls("get_order", '{"order_id": "#W1"}')) == ToolCall(
        id="c1", name="get_order", arguments={"order_id": "#W1"}
    )


def test_tool_call_wins_over_text() -> None:
    answer = calls("get_order", "{}").model_copy(update={"text": "Let me look."})
    assert isinstance(read_answer(answer), ToolCall)


TWO_CALLS = ModelAnswer(tool_calls=calls("a", "{}").tool_calls + calls("b", "{}").tool_calls)


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        (says(" \n"), "empty"),
        (TWO_CALLS, "got 2: a, b"),
        (calls("get_order", '{"order_id": '), "not valid JSON"),
        (calls("get_order", '["#W1"]'), "not a list of named values"),
        (ModelAnswer(text="Your order is", cut_off=True), "cut off"),
    ],
)
def test_bad_answer_gives_a_clear_error(answer: ModelAnswer, problem: str) -> None:
    with pytest.raises(BadAnswerError, match=problem) as error:
        read_answer(answer)
    assert error.value.answer is answer


def test_model_gets_the_rules_and_the_whole_chat() -> None:
    chat: list[ChatEvent] = [
        CustomerMessage(text="Where is #W1?"),
        ToolCall(id="c1", name="get_order", arguments={"order_id": "#W1"}),
        ToolResult(call_id="c1", text='{"status": "pending"}'),
        Reply(text="It is pending."),
        CustomerMessage(text="Thanks"),
    ]
    before = list(chat)
    model = FakeModel([says("You are welcome.")])
    step = decide(model, "Only cancel {pending} orders.", [], chat)

    assert step.decision == Reply(text="You are welcome.")
    assert (step.answer.tokens_in, step.answer.tokens_out) == (10, 2)
    assert chat == before
    system, *messages = model.questions[0]
    assert system["role"] == "system"
    assert "Only cancel {pending} orders." in system["content"]
    function = {"name": "get_order", "arguments": '{"order_id": "#W1"}'}
    assert messages == [
        {"role": "user", "content": "Where is #W1?"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": "c1", "type": "function", "function": function}],
        },
        {"role": "tool", "tool_call_id": "c1", "content": '{"status": "pending"}'},
        {"role": "assistant", "content": "It is pending."},
        {"role": "user", "content": "Thanks"},
    ]
