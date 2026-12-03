"""Lecture des fichiers sources et découpage en segments."""

import re
from pathlib import Path

_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+")


def read_text(path: Path) -> str:
    """Texte brut d'un fichier .md/.txt ou d'un PDF textuel (les PDF scannés sont vides)."""
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(path)
        return "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)
    return path.read_text(encoding="utf-8")


def _pieces(text: str, size: int) -> list[str]:
    """Paragraphes, eux-mêmes redécoupés en phrases (puis en tranches) s'ils sont trop longs."""
    pieces: list[str] = []
    for paragraph in _PARAGRAPH_SPLIT.split(text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) <= size:
            pieces.append(paragraph)
            continue
        for sentence in _SENTENCE_SPLIT.split(paragraph):
            pieces.extend(sentence[i : i + size] for i in range(0, len(sentence), size))
    return pieces


def split_text(text: str, *, size: int, overlap: int) -> list[str]:
    """Regroupe paragraphes et phrases en segments d'au plus `size` caractères.

    Chaque nouveau segment reprend la fin du précédent (`overlap` caractères) pour
    ne pas couper un fait en deux.
    """
    if overlap >= size:
        raise ValueError("overlap doit être inférieur à size")
    chunks: list[str] = []
    current = ""
    for piece in _pieces(text, size):
        candidate = f"{current}\n\n{piece}" if current else piece
        if len(candidate) <= size:
            current = candidate
            continue
        chunks.append(current)
        tail = current[-overlap:] if overlap else ""
        current = f"{tail}\n\n{piece}" if tail and len(tail) + len(piece) + 2 <= size else piece
    if current:
        chunks.append(current)
    return chunks
