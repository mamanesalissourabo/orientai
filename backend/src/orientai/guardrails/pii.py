"""Masquage des données personnelles par regex (léger, sans dépendance).

Masque emails et téléphones (et, en option, les @pseudos). Pas de détection de
noms : trop de faux positifs. Pour le téléphone, on écarte les moyennes, montants,
pourcentages et dates (8 à 15 chiffres requis, contexte monétaire exclu).
"""

import re
from dataclasses import dataclass, field

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(r"(?<![\d\w])\+?\d[\d .\-]{6,}\d(?![\d\w])")
_HANDLE_RE = re.compile(r"(?<![\w@.])@[A-Za-z0-9_]{3,}")
_DATE_RE = re.compile(r"^\s*\d{1,2}[ .\-]\d{1,2}[ .\-]\d{2,4}\s*$")

# Jetons de contexte qui signalent un NON-téléphone (montant, note, date, %).
_NOT_PHONE_CONTEXT = (
    "%", "/20", "fcfa", "mad", "eur", "usd", "cny", "try", "tnd", "rmb",
    "dinar", "dirham", "euro", "dollar", "yuan", "moyenne", "note", "points",
    "ects", "milliard", "million", "€", "$", "£",
)  # fmt: skip


@dataclass(frozen=True)
class PIIResult:
    text: str
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def found(self) -> bool:
        return bool(self.counts)


def _currency_context(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - 15) : start].lower() + " " + text[end : end + 6].lower()
    return any(token in window for token in _NOT_PHONE_CONTEXT)


def mask_pii(text: str, *, mask_handles: bool = False) -> PIIResult:
    """Renvoie le texte avec les PII remplacées par des jetons, et leur décompte."""
    if not text:
        return PIIResult(text or "")
    counts: dict[str, int] = {}

    def _count(kind: str, token: str) -> str:
        counts[kind] = counts.get(kind, 0) + 1
        return token

    out = _EMAIL_RE.sub(lambda _: _count("email", "[EMAIL MASQUÉ]"), text)

    def _phone(match: re.Match[str]) -> str:
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        if not 8 <= len(digits) <= 15:
            return raw
        if _DATE_RE.match(raw) or _currency_context(out, match.start(), match.end()):
            return raw
        return _count("phone", "[TÉLÉPHONE MASQUÉ]")

    out = _PHONE_RE.sub(_phone, out)
    if mask_handles:
        out = _HANDLE_RE.sub(lambda _: _count("handle", "[COMPTE MASQUÉ]"), out)
    return PIIResult(out, counts)
