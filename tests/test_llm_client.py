import asyncio
from types import SimpleNamespace

import httpx
import pytest
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    NotFoundError,
    OpenAIError,
    RateLimitError,
)

from app.core.llm_client import LLMClient, to_runtime_error

REQUEST = httpx.Request("POST", "http://example.test/v1/chat/completions")


def http_error(cls, status):
    return cls("boom", response=httpx.Response(status, request=REQUEST), body=None)


@pytest.mark.parametrize(
    "error, message",
    [
        (APITimeoutError(request=REQUEST), "LLM request timed out"),
        (APIConnectionError(request=REQUEST), "Unable to connect to the LLM server"),
        (http_error(NotFoundError, 404), "Requested model or resource not found"),
        (http_error(RateLimitError, 429), "API rate limit exceeded"),
        (http_error(AuthenticationError, 401), "Invalid API credentials"),
        (OpenAIError("anything else"), "Service Unavailable"),
    ],
)
def test_sdk_errors_become_short_runtime_errors(error, message):
    result = to_runtime_error(error)
    assert isinstance(result, RuntimeError)
    assert str(result) == message


def make_client(create):
    client = LLMClient.__new__(LLMClient)  # skip __init__, so no real clients are built
    client.async_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return client


def test_chat_returns_the_completion():
    async def create(**kwargs):
        return "a completion"

    assert asyncio.run(make_client(create).chat([{"role": "user", "content": "hi"}])) == "a completion"


def test_chat_turns_sdk_errors_into_runtime_errors():
    async def create(**kwargs):
        raise APITimeoutError(request=REQUEST)

    with pytest.raises(RuntimeError, match="timed out"):
        asyncio.run(make_client(create).chat([{"role": "user", "content": "hi"}]))


def test_two_chat_calls_run_at_the_same_time():
    async def create(**kwargs):
        await asyncio.sleep(0.3)
        return "ok"

    client = make_client(create)

    async def both():
        loop = asyncio.get_running_loop()
        start = loop.time()
        await asyncio.gather(client.chat([]), client.chat([]))
        return loop.time() - start

    assert asyncio.run(both()) < 0.5  # about 0.3 s together, not 0.6 s one after the other
