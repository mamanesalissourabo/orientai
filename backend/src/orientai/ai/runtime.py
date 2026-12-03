"""Assemblage des composants IA à partir des settings (point unique de construction).

Utilisé par la CLI et, en phase 2, par le lifespan de l'API (exposé via les dépendances).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from qdrant_client import AsyncQdrantClient

from orientai.ai.agent import AgentDeps, OrientationAgent
from orientai.ai.funnel import get_funnel_engine
from orientai.ai.llm import build_llm_client
from orientai.ai.prompts import get_prompt_library
from orientai.ai.tools import CostOfLivingDataset, ExchangeRateService
from orientai.core.config import Settings, resolve_path
from orientai.guardrails import Guardrails, ScopeChecker
from orientai.rag.embeddings import Embedder, SentenceTransformerEmbedder
from orientai.rag.retriever import Retriever
from orientai.rag.store import KnowledgeStore


@dataclass
class AIRuntime:
    settings: Settings
    embedder: Embedder
    store: KnowledgeStore
    agent: OrientationAgent


def build_embedder(settings: Settings) -> SentenceTransformerEmbedder:
    return SentenceTransformerEmbedder(
        settings.embedding_model,
        device=settings.embedding_device,
        cache_dir=str(resolve_path(settings.embedding_cache_dir))
        if settings.embedding_cache_dir
        else None,
    )


def build_qdrant(settings: Settings) -> AsyncQdrantClient:
    if settings.qdrant_path:
        return AsyncQdrantClient(path=str(resolve_path(settings.qdrant_path)))
    api_key = settings.qdrant_api_key.get_secret_value() if settings.qdrant_api_key else None
    return AsyncQdrantClient(url=settings.qdrant_url, api_key=api_key)


@asynccontextmanager
async def open_runtime(
    settings: Settings, *, embedder: Embedder | None = None
) -> AsyncIterator[AIRuntime]:
    embedder = embedder or build_embedder(settings)
    qdrant = build_qdrant(settings)
    async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as http:
        store = KnowledgeStore(qdrant, settings.qdrant_collection)
        deps = AgentDeps(
            llm=build_llm_client(settings, http),
            retriever=Retriever(
                store,
                embedder,
                top_k=settings.retrieval_top_k,
                min_score=settings.retrieval_min_score,
            ),
            guardrails=Guardrails(
                settings, ScopeChecker(embedder, threshold=settings.scope_threshold)
            ),
            funnel=get_funnel_engine(),
            prompts=get_prompt_library(),
            exchange_rates=ExchangeRateService(
                http,
                url_template=settings.exchange_rate_api_url,
                cache_seconds=settings.exchange_rate_cache_seconds,
            ),
            cost_of_living=CostOfLivingDataset.from_file(settings.cost_of_living_file),
            history_turns=settings.llm_history_turns,
        )
        try:
            yield AIRuntime(
                settings,
                embedder,
                store,
                OrientationAgent(deps, temperature=settings.llm_temperature),
            )
        finally:
            await qdrant.close()
