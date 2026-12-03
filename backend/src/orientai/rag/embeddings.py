"""Modèles d'embeddings derrière une interface commune.

`Embedder` est un protocole : le RAG et le contrôle de périmètre ne dépendent pas
d'une implémentation. En test, on injecte un embedder déterministe sans modèle.
"""

import hashlib
import math
import threading
from typing import Any, Protocol

from orientai.core.text import strip_accents


class Embedder(Protocol):
    @property
    def dimension(self) -> int: ...

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    """bge-m3 (multilingue, français) via sentence-transformers, chargé au premier usage.

    Les calculs sont synchrones : depuis du code async, appeler via asyncio.to_thread.
    """

    def __init__(
        self,
        model_name: str,
        *,
        device: str | None = None,
        cache_dir: str | None = None,
        batch_size: int = 16,
    ) -> None:
        self._model_name = model_name
        self._device = device
        self._cache_dir = cache_dir
        self._batch_size = batch_size
        self._model: Any = None
        self._lock = threading.Lock()

    def _get_model(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from sentence_transformers import SentenceTransformer
                    except ImportError as exc:  # pragma: no cover - dépend de l'installation
                        raise RuntimeError(
                            "sentence-transformers manquant : uv sync --extra ml"
                        ) from exc
                    self._model = SentenceTransformer(
                        self._model_name, device=self._device, cache_folder=self._cache_dir
                    )
        return self._model

    def warmup(self) -> None:
        self._get_model()

    @property
    def dimension(self) -> int:
        model = self._get_model()
        getter = getattr(model, "get_embedding_dimension", None) or (
            model.get_sentence_embedding_dimension
        )
        return int(getter())

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = self._get_model().encode(
            texts, batch_size=self._batch_size, normalize_embeddings=True, show_progress_bar=False
        )
        return [list(map(float, v)) for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class HashingEmbedder:
    """Embedder déterministe par sac de mots hachés : pour les tests, sans modèle.

    Deux textes partageant des mots ont une similarité positive, ce qui suffit à
    tester la recherche et le contrôle de périmètre de bout en bout.
    """

    def __init__(self, dimension: int = 256) -> None:
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self._dimension
        for token in strip_accents(text).split():
            token = "".join(c for c in token if c.isalnum())
            if len(token) < 3:
                continue
            digest = hashlib.md5(token.encode(), usedforsecurity=False).digest()
            vector[int.from_bytes(digest[:4], "little") % self._dimension] += 1.0
        norm = math.sqrt(sum(x * x for x in vector)) or 1.0
        return [x / norm for x in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)
