"""Accès à Qdrant : reconstruction sans coupure et recherche filtrée.

La recherche se fait sur un alias (ex. `orientai_kb`). Une reconstruction crée une
nouvelle collection, la remplit, puis bascule l'alias en une opération atomique :
le service ne voit jamais d'index vide ou à moitié rempli (le POC devait vider la
collection en place pour ne pas casser le serveur en cours d'exécution).
"""

import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from qdrant_client import AsyncQdrantClient, models

_FILTER_FIELDS = ("country_key", "type_key")


@dataclass(frozen=True)
class StoredChunk:
    id: str
    vector: list[float]
    payload: dict[str, str | int]


@dataclass(frozen=True)
class SearchHit:
    score: float
    payload: dict[str, object]


def chunk_id(file: str, index: int) -> str:
    """Identifiant stable d'un segment (UUID v5 du fichier et de sa position)."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file}#{index}"))


class KnowledgeStore:
    def __init__(self, client: AsyncQdrantClient, alias: str) -> None:
        self._client = client
        self._alias = alias

    @property
    def alias(self) -> str:
        return self._alias

    async def _current_target(self) -> str | None:
        response = await self._client.get_aliases()
        for alias in response.aliases:
            if alias.alias_name == self._alias:
                return alias.collection_name
        return None

    async def rebuild(
        self, chunks: Sequence[StoredChunk], *, dimension: int, batch_size: int = 128
    ) -> str:
        """Indexe `chunks` dans une nouvelle collection puis y bascule l'alias."""
        collection = f"{self._alias}_{time.strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
        await self._client.create_collection(
            collection,
            vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
        )
        for field in _FILTER_FIELDS:
            await self._client.create_payload_index(
                collection, field, field_schema=models.PayloadSchemaType.KEYWORD
            )
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            await self._client.upsert(
                collection,
                points=[
                    models.PointStruct(id=c.id, vector=c.vector, payload=c.payload) for c in batch
                ],
            )

        previous = await self._current_target()
        operations: list[models.AliasOperations] = []
        if previous:
            operations.append(
                models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=self._alias))
            )
        operations.append(
            models.CreateAliasOperation(
                create_alias=models.CreateAlias(collection_name=collection, alias_name=self._alias)
            )
        )
        await self._client.update_collection_aliases(change_aliases_operations=operations)

        # Nettoyage des anciennes versions (toutes sauf la nouvelle).
        for existing in (await self._client.get_collections()).collections:
            if existing.name.startswith(f"{self._alias}_") and existing.name != collection:
                await self._client.delete_collection(existing.name)
        return collection

    async def search(
        self,
        vector: list[float],
        *,
        top_k: int,
        min_score: float = 0.0,
        country_key: str | None = None,
        type_key: str | None = None,
    ) -> list[SearchHit]:
        conditions = [
            models.FieldCondition(key=key, match=models.MatchValue(value=value))
            for key, value in (("country_key", country_key), ("type_key", type_key))
            if value
        ]
        response = await self._client.query_points(
            self._alias,
            query=vector,
            limit=top_k,
            score_threshold=min_score,
            query_filter=models.Filter(must=conditions) if conditions else None,
            with_payload=True,
        )
        return [SearchHit(score=p.score, payload=dict(p.payload or {})) for p in response.points]

    async def is_ready(self) -> bool:
        return await self._current_target() is not None
