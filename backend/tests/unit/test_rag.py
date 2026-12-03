"""RAG de bout en bout sur Qdrant en mémoire avec un embedder factice."""

from pathlib import Path

import pytest
from qdrant_client import AsyncQdrantClient

from orientai.rag.chunking import split_text
from orientai.rag.embeddings import HashingEmbedder
from orientai.rag.ingest import ingest_knowledge_base
from orientai.rag.retriever import Retriever
from orientai.rag.sources import MissingSourceFilesError, load_sources, normalize_key
from orientai.rag.store import KnowledgeStore

METADATA = """
sources:
- file: bourses/maroc.md
  type: bourse
  country: Maroc
  source: AMCI, https://www.amci.ma/
  date: 2026-07-02
- file: bourses/turquie.md
  type: bourse
  country: Turquie
  source: Türkiye Bursları
  date: '2026-06'
"""


@pytest.fixture
def kb(tmp_path: Path) -> Path:
    (tmp_path / "bourses").mkdir()
    (tmp_path / "metadata.yaml").write_text(METADATA, encoding="utf-8")
    (tmp_path / "bourses" / "maroc.md").write_text(
        "# Bourse AMCI\n\nLa bourse AMCI finance les étudiants nigériens au Maroc.\n\n"
        "Le quota du Niger est fixé chaque année par l'AMCI.",
        encoding="utf-8",
    )
    (tmp_path / "bourses" / "turquie.md").write_text(
        "# Türkiye Bursları\n\nProgramme turc de bourses complètes, candidature en ligne.",
        encoding="utf-8",
    )
    # Fichier non déclaré : ne doit pas être indexé.
    (tmp_path / "bourses" / "brouillon.md").write_text("AMCI brouillon", encoding="utf-8")
    return tmp_path


@pytest.fixture
async def store() -> KnowledgeStore:
    return KnowledgeStore(AsyncQdrantClient(location=":memory:"), alias="kb_test")


def test_normalize_key() -> None:
    assert normalize_key("  Côte-d'Ivoire ") == "cote d'ivoire"
    assert normalize_key("MAROC") == "maroc"


def test_load_sources_validates_dates(kb: Path) -> None:
    entries = load_sources(kb)
    assert [e.date for e in entries] == ["2026-07-02", "2026-06"]
    assert entries[0].payload["country_key"] == "maroc"


def test_load_sources_fails_on_missing_file(kb: Path) -> None:
    (kb / "bourses" / "turquie.md").unlink()
    with pytest.raises(MissingSourceFilesError):
        load_sources(kb)


def test_split_text_respects_size_and_overlap() -> None:
    text = "\n\n".join(f"Paragraphe {i}. " + "mot " * 40 for i in range(10))
    chunks = split_text(text, size=300, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 300 for c in chunks)


def test_split_text_rejects_bad_overlap() -> None:
    with pytest.raises(ValueError):
        split_text("abc", size=10, overlap=10)


async def test_ingest_then_search_with_filters(kb: Path, store: KnowledgeStore) -> None:
    embedder = HashingEmbedder()
    report = await ingest_knowledge_base(kb, store, embedder, chunk_size=500, chunk_overlap=50)
    assert report.sources == 2
    assert report.chunks >= 2
    assert await store.is_ready()

    retriever = Retriever(store, embedder, top_k=5, min_score=0.0)
    passages = await retriever.search("bourse AMCI quota Niger Maroc")
    assert passages[0].country == "Maroc"
    assert passages[0].citation == "AMCI, https://www.amci.ma/ (2026-07-02)"
    assert all("brouillon" not in p.text for p in passages)

    turkish = await retriever.search("programme bourses candidature", country="turquie")
    assert turkish
    assert {p.country for p in turkish} == {"Turquie"}


async def test_rebuild_swaps_alias_and_drops_old_collection(
    kb: Path, store: KnowledgeStore
) -> None:
    embedder = HashingEmbedder()
    first = await ingest_knowledge_base(kb, store, embedder, chunk_size=500, chunk_overlap=50)
    second = await ingest_knowledge_base(kb, store, embedder, chunk_size=500, chunk_overlap=50)
    assert first.collection != second.collection

    client = store._client
    names = {c.name for c in (await client.get_collections()).collections}
    assert names == {second.collection}
    retriever = Retriever(store, embedder, top_k=10, min_score=-1.0)
    assert len(await retriever.search("bourse")) == second.chunks  # pas de doublons
