"""Clients LLM : protocole HTTP simulé (Ollama NDJSON, OpenAI SSE)."""

import json

import httpx
import pytest
import respx
from pydantic import BaseModel

from orientai.ai.llm import (
    ChatMessage,
    LLMOutputError,
    LLMUnavailableError,
    OllamaClient,
    OpenAICompatibleClient,
)

MESSAGES = [ChatMessage(role="user", content="Bonjour")]


class Intent(BaseModel):
    intent: str


@respx.mock
async def test_ollama_stream() -> None:
    lines = [
        {"message": {"content": "Bon"}, "done": False},
        {"message": {"content": "jour"}, "done": False},
        {"message": {"content": ""}, "done": True},
    ]
    route = respx.post("http://ollama.test/api/chat").mock(
        return_value=httpx.Response(200, text="\n".join(json.dumps(x) for x in lines))
    )
    async with httpx.AsyncClient() as http:
        client = OllamaClient(http, base_url="http://ollama.test/", model="qwen3:4b")
        chunks = [c async for c in client.stream(MESSAGES, temperature=0.3)]
    assert "".join(chunks) == "Bonjour"
    sent = json.loads(route.calls[0].request.content)
    assert sent["think"] is False
    assert sent["options"]["temperature"] == 0.3
    assert sent["options"]["num_ctx"] == 8192  # jamais la fenêtre par défaut (4096) d'Ollama


@respx.mock
async def test_ollama_json_constrained_by_schema() -> None:
    route = respx.post("http://ollama.test/api/chat").mock(
        return_value=httpx.Response(200, json={"message": {"content": '{"intent": "bourse"}'}})
    )
    async with httpx.AsyncClient() as http:
        client = OllamaClient(http, base_url="http://ollama.test", model="m")
        result = await client.complete_json(MESSAGES, Intent)
    assert result.intent == "bourse"
    sent = json.loads(route.calls[0].request.content)
    assert sent["format"]["properties"]["intent"]["type"] == "string"
    assert sent["options"]["temperature"] == 0


@respx.mock
async def test_ollama_invalid_json_raises_output_error() -> None:
    respx.post("http://ollama.test/api/chat").mock(
        return_value=httpx.Response(200, json={"message": {"content": "pas du json"}})
    )
    async with httpx.AsyncClient() as http:
        with pytest.raises(LLMOutputError):
            await OllamaClient(http, base_url="http://ollama.test", model="m").complete_json(
                MESSAGES, Intent
            )


@respx.mock
async def test_ollama_unreachable() -> None:
    respx.post("http://ollama.test/api/chat").mock(side_effect=httpx.ConnectError("refused"))
    async with httpx.AsyncClient() as http:
        client = OllamaClient(http, base_url="http://ollama.test", model="m")
        with pytest.raises(LLMUnavailableError):
            [c async for c in client.stream(MESSAGES, temperature=0)]


@respx.mock
async def test_openai_compatible_stream_and_auth() -> None:
    sse = "\n".join(
        [
            'data: {"choices": [{"delta": {"content": "Sa"}}]}',
            "",
            'data: {"choices": [{"delta": {"content": "lut"}}]}',
            "data: [DONE]",
        ]
    )
    route = respx.post("http://vllm.test/v1/chat/completions").mock(
        return_value=httpx.Response(200, text=sse)
    )
    async with httpx.AsyncClient() as http:
        client = OpenAICompatibleClient(
            http, base_url="http://vllm.test", model="qwen", api_key="secret"
        )
        chunks = [c async for c in client.stream(MESSAGES, temperature=0.2)]
    assert "".join(chunks) == "Salut"
    assert route.calls[0].request.headers["Authorization"] == "Bearer secret"


@respx.mock
async def test_openai_compatible_json() -> None:
    respx.post("http://vllm.test/v1/chat/completions").mock(
        return_value=httpx.Response(
            200, json={"choices": [{"message": {"content": '{"intent": "concours"}'}}]}
        )
    )
    async with httpx.AsyncClient() as http:
        client = OpenAICompatibleClient(http, base_url="http://vllm.test", model="qwen")
        assert (await client.complete_json(MESSAGES, Intent)).intent == "concours"


async def _chunks(*parts: str):  # type: ignore[no-untyped-def]
    for part in parts:
        yield part


async def test_filter_thinking_drops_leading_block() -> None:
    from orientai.ai.llm.base import filter_thinking

    out = [
        c
        async for c in filter_thinking(_chunks("<thi", "nk>je réfléchis", "</think>\n", "Bonjour"))
    ]
    assert "".join(out) == "Bonjour"


async def test_filter_thinking_passthrough_without_block() -> None:
    from orientai.ai.llm.base import filter_thinking

    out = [c async for c in filter_thinking(_chunks("Bon", "jour <think> au milieu"))]
    assert "".join(out) == "Bonjour <think> au milieu"


def test_strip_thinking() -> None:
    from orientai.ai.llm.base import strip_thinking

    assert strip_thinking('<think>hmm</think>\n{"a": 1}') == '{"a": 1}'
