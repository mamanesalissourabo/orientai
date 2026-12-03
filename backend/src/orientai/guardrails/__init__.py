"""Garde-fous indépendants du LLM : périmètre, anti-injection, données personnelles."""

from orientai.guardrails.injection import SanitizedPassage, sanitize_passage_text, wrap_as_data
from orientai.guardrails.pii import PIIResult, mask_pii
from orientai.guardrails.pipeline import Guardrails, ProtectedPassages
from orientai.guardrails.scope import ScopeChecker, ScopeResult

__all__ = [
    "Guardrails",
    "PIIResult",
    "ProtectedPassages",
    "SanitizedPassage",
    "ScopeChecker",
    "ScopeResult",
    "mask_pii",
    "sanitize_passage_text",
    "wrap_as_data",
]
