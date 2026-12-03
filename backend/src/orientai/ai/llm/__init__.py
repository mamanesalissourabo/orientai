"""Modèles de langage : interface commune et implémentations."""

import httpx

from orientai.ai.llm.base import (
    ChatMessage,
    LLMClient,
    LLMOutputError,
    LLMUnavailableError,
)
from orientai.ai.llm.ollama import OllamaClient
from orientai.ai.llm.openai_compatible import OpenAICompatibleClient
from orientai.core.config import Settings


def build_llm_client(settings: Settings, http: httpx.AsyncClient) -> LLMClient:
    """Choisit l'implémentation selon LLM_PROVIDER."""
    if settings.llm_provider == "openai_compatible":
        api_key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
        return OpenAICompatibleClient(
            http, base_url=settings.llm_base_url, model=settings.llm_model, api_key=api_key
        )
    return OllamaClient(
        http,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        context_window=settings.llm_context_window,
        keep_alive=settings.llm_keep_alive,
    )


__all__ = [
    "ChatMessage",
    "LLMClient",
    "LLMOutputError",
    "LLMUnavailableError",
    "OllamaClient",
    "OpenAICompatibleClient",
    "build_llm_client",
]
