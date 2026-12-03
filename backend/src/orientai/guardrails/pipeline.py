"""Façade des garde-fous utilisée par l'agent.

- check_input : contrôle de périmètre sur la question de l'utilisateur ;
- protect_passages : neutralisation d'injection + encadrement en donnée ;
- safe_for_log : masquage des PII avant journalisation.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from orientai.core.config import Settings
from orientai.guardrails.injection import sanitize_passage_text, wrap_as_data
from orientai.guardrails.pii import mask_pii
from orientai.guardrails.scope import ScopeChecker, ScopeResult


@dataclass(frozen=True)
class ProtectedPassages:
    texts: list[str]
    injection_detected: bool


class Guardrails:
    def __init__(self, settings: Settings, scope_checker: ScopeChecker) -> None:
        self._settings = settings
        self._scope = scope_checker

    @property
    def enabled(self) -> bool:
        return self._settings.guardrails_enabled

    def check_input(self, query: str) -> ScopeResult:
        if not (self.enabled and self._settings.scope_enabled):
            return ScopeResult(True, 1.0, "disabled", "contrôle de périmètre désactivé")
        return self._scope.check(query)

    def protect_passages(self, texts: Sequence[str]) -> ProtectedPassages:
        """Rend chaque passage non exécutable par le LLM (sans jamais le supprimer)."""
        protected: list[str] = []
        flagged = False
        for text in texts:
            if self.enabled and self._settings.injection_enabled:
                sanitized = sanitize_passage_text(text)
                text = sanitized.text
                flagged = flagged or sanitized.flagged
            if self.enabled and self._settings.pii_mask_passages:
                text = mask_pii(text, mask_handles=self._settings.pii_mask_handles).text
            protected.append(wrap_as_data(text) if self.enabled else text)
        return ProtectedPassages(protected, flagged)

    def safe_for_log(self, text: str) -> str:
        if not self._settings.pii_masking_enabled:
            return text
        return mask_pii(text, mask_handles=self._settings.pii_mask_handles).text
