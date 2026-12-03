"""Interface commune des modèles de langage.

L'agent ne connaît que `LLMClient` : Ollama (dev) et un serveur compatible OpenAI
(vLLM sur Azure en prod) en sont deux implémentations interchangeables.
"""

import re
from collections.abc import AsyncIterator
from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel

from orientai.core.errors import ServiceUnavailableError

Role = Literal["system", "user", "assistant"]
SchemaT = TypeVar("SchemaT", bound=BaseModel)


class ChatMessage(BaseModel):
    role: Role
    content: str


class LLMUnavailableError(ServiceUnavailableError):
    """Le modèle de langage ne répond pas."""


class LLMOutputError(Exception):
    """La sortie structurée du modèle ne respecte pas le schéma attendu."""


class LLMClient(Protocol):
    def stream(self, messages: list[ChatMessage], *, temperature: float) -> AsyncIterator[str]:
        """Génère la réponse morceau par morceau."""
        ...

    async def complete_json(self, messages: list[ChatMessage], schema: type[SchemaT]) -> SchemaT:
        """Sortie contrainte par un schéma JSON (température 0), validée par Pydantic."""
        ...


def parse_json_output[SchemaT: BaseModel](raw: str, schema: type[SchemaT]) -> SchemaT:
    try:
        return schema.model_validate_json(raw)
    except ValueError as exc:
        raise LLMOutputError(f"Sortie non conforme à {schema.__name__}") from exc


_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def strip_thinking(text: str) -> str:
    """Retire un éventuel bloc de raisonnement <think>…</think> (modèles « thinking »)."""
    return _THINK_RE.sub("", text).strip()


async def filter_thinking(chunks: AsyncIterator[str]) -> AsyncIterator[str]:
    """Supprime d'un flux un bloc <think>…</think> placé en tête de réponse."""
    buffer = ""
    passthrough = False
    async for chunk in chunks:
        if passthrough:
            yield chunk
            continue
        buffer += chunk
        stripped = buffer.lstrip()
        if stripped.startswith("<think>"):
            if "</think>" in stripped:
                passthrough = True
                rest = stripped.split("</think>", 1)[1].lstrip()
                if rest:
                    yield rest
        elif len(stripped) >= len("<think>") or not "<think>".startswith(stripped):
            passthrough = True
            yield buffer
