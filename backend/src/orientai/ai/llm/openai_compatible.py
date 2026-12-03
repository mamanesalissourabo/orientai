"""Client pour un serveur compatible OpenAI (vLLM sur Azure en production)."""

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from orientai.ai.llm.base import (
    ChatMessage,
    LLMUnavailableError,
    SchemaT,
    parse_json_output,
)


class OpenAICompatibleClient:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        base_url: str,
        model: str,
        api_key: str | None = None,
    ) -> None:
        self._client = client
        self._url = f"{base_url.rstrip('/')}/v1/chat/completions"
        self._model = model
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    def _body(self, messages: list[ChatMessage], **extra: Any) -> dict[str, Any]:
        return {"model": self._model, "messages": [m.model_dump() for m in messages], **extra}

    async def stream(
        self, messages: list[ChatMessage], *, temperature: float
    ) -> AsyncIterator[str]:
        body = self._body(messages, stream=True, temperature=temperature)
        try:
            async with self._client.stream(
                "POST", self._url, json=body, headers=self._headers
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line.removeprefix("data:").strip()
                    if data == "[DONE]":
                        return
                    choices = json.loads(data).get("choices") or [{}]
                    if content := choices[0].get("delta", {}).get("content"):
                        yield content
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"Serveur LLM injoignable ({type(exc).__name__})") from exc

    async def complete_json(self, messages: list[ChatMessage], schema: type[SchemaT]) -> SchemaT:
        body = self._body(
            messages,
            temperature=0,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
            },
        )
        try:
            response = await self._client.post(self._url, json=body, headers=self._headers)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"Serveur LLM injoignable ({type(exc).__name__})") from exc
        choices = response.json().get("choices") or [{}]
        return parse_json_output(choices[0].get("message", {}).get("content", ""), schema)
