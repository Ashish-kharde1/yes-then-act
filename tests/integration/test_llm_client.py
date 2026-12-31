"""The real client against a small fake model server on this computer."""

import json
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import litellm
import pytest

from yes_then_act.llm.client import LiteLLMModel, ModelConfig

HELLO = [{"role": "user", "content": "Hi"}]
TOOL = {"type": "function", "function": {"name": "get_order", "parameters": {"type": "object"}}}


def answer(message: dict[str, Any], finish_reason: str = "stop") -> dict[str, Any]:
    return {
        "id": "1",
        "object": "chat.completion",
        "created": 0,
        "model": "fake",
        "choices": [
            {
                "index": 0,
                "finish_reason": finish_reason,
                "message": {"role": "assistant", "content": None, **message},
            }
        ],
        "usage": {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14},
    }


class FakeServer(HTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.script: list[tuple[int, dict[str, Any]]] = []  # status and body, one per request
        self.requests: list[dict[str, Any]] = []
        self.delay = 0.0


class Handler(BaseHTTPRequestHandler):
    server: FakeServer

    def do_POST(self) -> None:
        self.server.requests.append(
            json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        )
        time.sleep(self.server.delay)
        status, body = self.server.script.pop(0)
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[FakeServer]:
    fake = FakeServer()
    threading.Thread(target=fake.serve_forever, args=(0.01,), daemon=True).start()
    yield fake
    fake.shutdown()
    fake.server_close()


def client(server: FakeServer, timeout_seconds: float = 10) -> LiteLLMModel:
    return LiteLLMModel(
        ModelConfig(
            name="hosted_vllm/fake",
            api_base=f"http://127.0.0.1:{server.server_port}/v1",
            temperature=0,
            timeout_seconds=timeout_seconds,
            max_retries=2,
            retry_wait_seconds=0,
            extra_body={"reasoning_effort": "low"},
        )
    )


def test_text_answer_and_token_count(server: FakeServer) -> None:
    server.script = [(200, answer({"content": "Hello"}))]
    result = client(server).ask(HELLO, [])
    assert (result.text, result.tool_calls, result.cut_off) == ("Hello", [], False)
    assert (result.tokens_in, result.tokens_out) == (11, 3)
    assert result.raw["choices"][0]["message"]["content"] == "Hello"


def test_tool_call_answer_and_what_is_sent(server: FakeServer) -> None:
    function = {"name": "get_order", "arguments": '{"order_id": "#W1"}'}
    call = {"id": "c1", "type": "function", "function": function}
    server.script = [(200, answer({"tool_calls": [call]}, "tool_calls"))]
    result = client(server).ask(HELLO, [TOOL])
    assert result.text == ""
    assert result.tool_calls[0].model_dump() == {"id": "c1", **function}
    sent = server.requests[0]
    assert sent["messages"] == HELLO
    assert sent["tools"] == [TOOL]
    assert sent["temperature"] == 0
    assert sent["reasoning_effort"] == "low"


def test_cut_off_answer_is_marked(server: FakeServer) -> None:
    server.script = [(200, answer({"content": "Your order is"}, "length"))]
    assert client(server).ask(HELLO, []).cut_off


def test_temporary_error_is_tried_again(server: FakeServer) -> None:
    server.script = [(503, {}), (500, {}), (200, answer({"content": "Hello"}))]
    assert client(server).ask(HELLO, []).text == "Hello"
    assert len(server.requests) == 3


def test_gives_up_after_the_last_retry(server: FakeServer) -> None:
    server.script = [(503, {})] * 9
    with pytest.raises(litellm.exceptions.ServiceUnavailableError):
        client(server).ask(HELLO, [])
    assert len(server.requests) == 3


def test_wrong_request_is_not_tried_again(server: FakeServer) -> None:
    server.script = [(400, {"error": {"message": "bad request"}})] * 9
    with pytest.raises(litellm.exceptions.BadRequestError):
        client(server).ask(HELLO, [])
    assert len(server.requests) == 1


def test_slow_model_times_out(server: FakeServer) -> None:
    server.delay = 0.5
    server.script = [(200, answer({"content": "Too late"}))] * 3
    with pytest.raises(litellm.exceptions.Timeout):
        client(server, timeout_seconds=0.1).ask(HELLO, [])
