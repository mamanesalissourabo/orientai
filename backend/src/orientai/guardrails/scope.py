"""Contrôle de périmètre hybride, à biais permissif.

1. Court-circuit lexical : un mot-clé « orientation » évident -> dans le périmètre,
   sans embedding.
2. Sinon, voie sémantique : marge = max cos(requête, ancres_in) - max cos(requête,
   ancres_off). Dans le périmètre si marge > seuil (seuil négatif par défaut : il faut
   être nettement plus proche du hors-sujet pour être refusé).

Fail-open : requête vide, modèle indisponible ou erreur -> dans le périmètre. Mieux
vaut répondre à un cas limite que refuser un étudiant.
"""

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from orientai.core.text import strip_accents
from orientai.guardrails.anchors import IN_SCOPE_ANCHORS, LEXICAL_KEYWORDS, OFF_SCOPE_ANCHORS
from orientai.rag.embeddings import Embedder

_TOKEN_RE = re.compile(r"[a-z0-9]+")

ScopeMethod = Literal["lexical", "semantic", "empty", "error", "disabled"]


@dataclass(frozen=True)
class ScopeResult:
    in_scope: bool
    score: float
    method: ScopeMethod
    reason: str


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


class ScopeChecker:
    """Décide si une requête relève de l'orientation post-bac."""

    def __init__(
        self,
        embedder: Embedder,
        *,
        threshold: float = -0.05,
        in_anchors: Sequence[str] = IN_SCOPE_ANCHORS,
        off_anchors: Sequence[str] = OFF_SCOPE_ANCHORS,
        keywords: frozenset[str] = LEXICAL_KEYWORDS,
    ) -> None:
        self._embedder = embedder
        self._threshold = threshold
        self._in_anchors = in_anchors
        self._off_anchors = off_anchors
        self._keywords = keywords
        self._anchor_vectors: tuple[list[list[float]], list[list[float]]] | None = None

    def _lexical_hit(self, query: str) -> bool:
        return bool(set(_TOKEN_RE.findall(strip_accents(query))) & self._keywords)

    def _anchors(self) -> tuple[list[list[float]], list[list[float]]]:
        if self._anchor_vectors is None:
            self._anchor_vectors = (
                self._embedder.embed_documents(list(self._in_anchors)),
                self._embedder.embed_documents(list(self._off_anchors)),
            )
        return self._anchor_vectors

    def check(self, query: str) -> ScopeResult:
        if not query.strip():
            return ScopeResult(True, 1.0, "empty", "requête vide -> autorisée")
        if self._lexical_hit(query):
            return ScopeResult(True, 1.0, "lexical", "mot-clé orientation détecté")
        try:
            vector = self._embedder.embed_query(query)
            ins, offs = self._anchors()
            sim_in = max(_cosine(vector, a) for a in ins)
            sim_off = max(_cosine(vector, a) for a in offs)
        except Exception as exc:  # fail-open volontaire
            return ScopeResult(True, 0.0, "error", f"fail-open : {exc}")
        margin = sim_in - sim_off
        return ScopeResult(
            margin > self._threshold,
            margin,
            "semantic",
            f"in={sim_in:.3f} off={sim_off:.3f} marge={margin:.3f} seuil={self._threshold}",
        )
