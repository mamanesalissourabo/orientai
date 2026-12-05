"""Ingestion : sources déclarées -> segments -> embeddings -> Qdrant."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from orientai.core.logging import get_logger
from orientai.rag.chunking import read_text, split_text
from orientai.rag.embeddings import Embedder
from orientai.rag.sources import SourceEntry, load_sources
from orientai.rag.store import KnowledgeStore, StoredChunk, chunk_id

logger = get_logger(__name__)


@dataclass
class IngestReport:
    collection: str = ""
    sources: int = 0
    chunks: int = 0
    empty_sources: list[str] = field(default_factory=list)


def build_chunks(
    knowledge_base_dir: Path, sources: list[SourceEntry], *, size: int, overlap: int
) -> tuple[list[tuple[str, dict[str, str | int]]], list[str]]:
    """Découpe les sources ; renvoie les segments (texte, métadonnées) et les sources vides."""
    chunks: list[tuple[str, dict[str, str | int]]] = []
    empty: list[str] = []
    for entry in sources:
        text = read_text(knowledge_base_dir / entry.file).strip()
        if not text:
            empty.append(entry.file)  # ex. PDF scanné non OCRisé
            continue
        for index, piece in enumerate(split_text(text, size=size, overlap=overlap)):
            chunks.append((piece, {**entry.payload, "chunk_index": index, "text": piece}))
    return chunks, empty


async def ingest_knowledge_base(
    knowledge_base_dir: Path,
    store: KnowledgeStore,
    embedder: Embedder,
    *,
    chunk_size: int,
    chunk_overlap: int,
    batch_size: int = 32,
    on_progress: Callable[[int, int], None] | None = None,
) -> IngestReport:
    sources = load_sources(knowledge_base_dir)
    chunks, empty = await asyncio.to_thread(
        build_chunks, knowledge_base_dir, sources, size=chunk_size, overlap=chunk_overlap
    )
    if empty:
        logger.warning("ingest.empty_sources", files=empty)

    stored: list[StoredChunk] = []
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        vectors = await asyncio.to_thread(embedder.embed_documents, [text for text, _ in batch])
        stored.extend(
            StoredChunk(
                id=chunk_id(str(meta["file"]), int(meta["chunk_index"])),
                vector=vector,
                payload=meta,
            )
            for (_, meta), vector in zip(batch, vectors, strict=True)
        )
        logger.info("ingest.progress", embedded=len(stored), total=len(chunks))
        if on_progress:
            on_progress(len(stored), len(chunks))

    collection = await store.rebuild(stored, dimension=embedder.dimension)
    report = IngestReport(collection, len(sources) - len(empty), len(stored), empty)
    logger.info("ingest.done", collection=collection, sources=report.sources, chunks=report.chunks)
    return report
