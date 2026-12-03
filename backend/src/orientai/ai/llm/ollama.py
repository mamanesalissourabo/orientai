"""Client Ollama (développement, GPU local)."""

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from orientai.ai.llm.base import (
    ChatMessage,
    LLMUnavailableError,
    SchemaT,
    filter_thinking,
    parse_json_output,
    strip_thinking,
)


class OllamaClient:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        base_url: str,
        model: str,
        context_window: int = 8192,
        keep_alive: str = "30m",
    ) -> None:
        self._client = client
        self._url = f"{base_url.rstrip('/')}/api/chat"
        self._model = model
        self._context_window = context_window
        self._keep_alive = keep_alive

    def _body(
        self, messages: list[ChatMessage], *, temperature: float, **extra: Any
    ) -> dict[str, Any]:
        # think=False : les modèles Qwen3 n'exposent pas leur raisonnement (plus rapide).
        # num_ctx explicite : sinon Ollama tronque silencieusement les prompts longs.
        return {
            "model": self._model,
            "messages": [m.model_dump() for m in messages],
            "think": False,
            "keep_alive": self._keep_alive,
            "options": {"temperature": temperature, "num_ctx": self._context_window},
            **extra,
        }

    def stream(self, messages: list[ChatMessage], *, temperature: float) -> AsyncIterator[str]:
        return filter_thinking(self._stream(messages, temperature=temperature))

    async def _stream(
        self, messages: list[ChatMessage], *, temperature: float
    ) -> AsyncIterator[str]:
        body = self._body(messages, temperature=temperature, stream=True)
        try:
            async with self._client.stream("POST", self._url, json=body) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    if error := chunk.get("error"):
                        raise LLMUnavailableError(f"Ollama : {error}")
                    if content := chunk.get("message", {}).get("content"):
                        yield content
                    if chunk.get("done"):
                        return
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"Ollama injoignable ({type(exc).__name__})") from exc

    async def complete_json(self, messages: list[ChatMessage], schema: type[SchemaT]) -> SchemaT:
        body = self._body(messages, temperature=0, stream=False, format=schema.model_json_schema())
        try:
            response = await self._client.post(self._url, json=body)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"Ollama injoignable ({type(exc).__name__})") from exc
        content = response.json().get("message", {}).get("content", "")
        return parse_json_output(strip_thinking(content), schema)
