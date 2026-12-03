"""Utilitaires de normalisation de texte partagés."""

import unicodedata


def strip_accents(text: str) -> str:
    """Minuscules sans accents (« Études » -> « etudes »)."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()
