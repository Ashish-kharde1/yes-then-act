"""Sends the chat to an AI model and returns its raw answer. Decides nothing itself."""

import time
from collections.abc import Sequence
from typing import Any

import litellm
from pydantic import BaseModel, ConfigDict, Field

from yes_then_act.llm.model import ModelAnswer, RawToolCall

# Only problems that can go away by themselves. A wrong request fails at once.
TEMPORARY_ERRORS = (
    litellm.exceptions.Timeout,
    litellm.exceptions.APIConnectionError,
    litellm.exceptions.RateLimitError,
    litellm.exceptions.InternalServerError,
    litellm.exceptions.ServiceUnavailableError,
)


class ModelConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    api_base: str | None = None
    temperature: float
    timeout_seconds: float = Field(gt=0)
    max_retries: int = Field(ge=0)
    retry_wait_seconds: float = Field(default=1.0, ge=0)
    extra_body: dict[str, Any] = {}


class LiteLLMModel:
    def __init__(self, config: ModelConfig) -> None:
        self.config = config

    def ask(
        self, messages: Sequence[dict[str, Any]], tools: Sequence[dict[str, Any]]
    ) -> ModelAnswer:
        for attempt in range(self.config.max_retries + 1):
            try:
                return self._ask_once(messages, tools)
            except TEMPORARY_ERRORS:
                if attempt == self.config.max_retries:
                    raise
                time.sleep(self.config.retry_wait_seconds * 2**attempt)
        raise AssertionError("unreachable: the last attempt returns or raises")

    def _ask_once(
        self, messages: Sequence[dict[str, Any]], tools: Sequence[dict[str, Any]]
    ) -> ModelAnswer:
        response = litellm.completion(
            model=self.config.name,
            api_base=self.config.api_base,
            messages=list(messages),
            tools=list(tools) or None,
            temperature=self.config.temperature,
            timeout=self.config.timeout_seconds,
            extra_body=self.config.extra_body,
            max_retries=0,  # retries happen only in ask(), so they are counted once
        )
        choice = response.choices[0]
        return ModelAnswer(
            text=choice.message.content or "",
            tool_calls=[
                RawToolCall(id=c.id, name=c.function.name, arguments=c.function.arguments)
                for c in choice.message.tool_calls or []
            ],
            cut_off=choice.finish_reason == "length",
            tokens_in=response.usage.prompt_tokens,
            tokens_out=response.usage.completion_tokens,
            raw=response.to_dict(),
        )
