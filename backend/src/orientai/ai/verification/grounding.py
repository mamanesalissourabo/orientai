"""Vérification d'une réponse générée par rapport aux données fournies au LLM.

La réponse est diffusée en direct : on ne peut pas la remplacer après coup. Le
rapport est donc envoyé au client (avertissement affiché) et enregistré, ce qui
permet aussi de mesurer la fiabilité du modèle (taux de réponses signalées).

Contrôles :
- chiffre non sourcé : tout nombre d'au moins 3 chiffres (montant, année, taux) doit
  figurer dans le contexte (passages, outils, message ou profil de l'étudiant) ;
- établissement prématuré : aucun établissement ou programme cité avant que la
  destination soit choisie, sauf si l'étudiant l'a nommé lui-même ou, pour une
  question factuelle explicite, s'il figure dans les données sourcées fournies ;
- citation manquante : si des passages ont été fournis, la réponse doit citer une source.
"""

import re
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel

_NUMBER_RE = re.compile(r"\d(?:[\d\s  .,]*\d)?")
_SEPARATORS_RE = re.compile(r"[\s  .,]")

IssueKind = Literal["unsupported_number", "premature_institution", "missing_citation"]


class VerificationIssue(BaseModel):
    kind: IssueKind
    detail: str


class VerificationReport(BaseModel):
    issues: list[VerificationIssue] = []

    @property
    def grounded(self) -> bool:
        return not self.issues


_DECIMAL_TAIL_RE = re.compile(r"[.,]\d{1,2}$")


def _forms(raw: str) -> set[str]:
    """Formes comparables d'un nombre : « 61 500,00 », « 61,500.00 » et « 61500 » -> « 61500 »."""
    raw = raw.strip()
    forms = {_SEPARATORS_RE.sub("", raw)}
    if _DECIMAL_TAIL_RE.search(raw):
        forms.add(_SEPARATORS_RE.sub("", _DECIMAL_TAIL_RE.sub("", raw)))
    return {f for f in forms if len(f) >= 3}


def _numbers(text: str) -> list[set[str]]:
    """Nombres d'au moins 3 chiffres, chacun avec ses formes équivalentes."""
    numbers = []
    for match in _NUMBER_RE.findall(text):
        # Les espaces multiples séparent deux nombres distincts.
        for part in re.split(r"\s{2,}", match):
            if forms := _forms(part):
                numbers.append(forms)
    return numbers


def _mentions(term: str, text: str) -> bool:
    flags = 0 if term.isupper() else re.IGNORECASE  # sigles sensibles à la casse (ENA ≠ « ena »)
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, flags) is not None


def verify_answer(
    answer: str,
    *,
    context: str,
    user_text: str,
    has_passages: bool,
    institutions_allowed: bool,
    institution_terms: Sequence[str],
    sourced_institutions_ok: bool = False,
) -> VerificationReport:
    issues: list[VerificationIssue] = []

    known = set().union(*_numbers(context), *_numbers(user_text))
    unsupported = {min(forms) for forms in _numbers(answer) if not forms & known}
    for number in sorted(unsupported):
        issues.append(VerificationIssue(kind="unsupported_number", detail=number))

    if not institutions_allowed:
        for term in institution_terms:
            if not _mentions(term, answer) or _mentions(term, user_text):
                continue
            if sourced_institutions_ok and _mentions(term, context):
                continue
            issues.append(VerificationIssue(kind="premature_institution", detail=term))

    if has_passages and not re.search(r"\bsource", answer, re.IGNORECASE):
        issues.append(VerificationIssue(kind="missing_citation", detail="aucune source citée"))

    return VerificationReport(issues=issues)
