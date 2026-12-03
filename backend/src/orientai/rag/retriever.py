"""Recherche des passages pertinents, avec leurs sources (pas de synthèse ici)."""

import asyncio

from pydantic import BaseModel

from orientai.rag.embeddings import Embedder
from orientai.rag.sources import normalize_key
from orientai.rag.store import KnowledgeStore


class Passage(BaseModel):
    text: str
    score: float
    source: str
    country: str
    type: str
    date: str
    file: str

    @property
    def citation(self) -> str:
        return f"{self.source} ({self.date})" if self.date else self.source


class Retriever:
    def __init__(
        self, store: KnowledgeStore, embedder: Embedder, *, top_k: int, min_score: float
    ) -> None:
        self._store = store
        self._embedder = embedder
        self._top_k = top_k
        self._min_score = min_score

    async def search(
        self,
        query: str,
        *,
        country: str | None = None,
        doc_type: str | None = None,
        top_k: int | None = None,
    ) -> list[Passage]:
        vector = await asyncio.to_thread(self._embedder.embed_query, query)
        hits = await self._store.search(
            vector,
            top_k=top_k or self._top_k,
            min_score=self._min_score,
            country_key=normalize_key(country) if country else None,
            type_key=normalize_key(doc_type) if doc_type else None,
        )
        return [
            Passage(
                text=str(hit.payload.get("text", "")),
                score=hit.score,
                source=str(hit.payload.get("source", "inconnu")),
                country=str(hit.payload.get("country", "inconnu")),
                type=str(hit.payload.get("type", "inconnu")),
                date=str(hit.payload.get("date", "")),
                file=str(hit.payload.get("file", "")),
            )
            for hit in hits
        ]
