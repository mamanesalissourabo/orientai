"""Validation par le code de la mise à jour du profil proposée par le LLM.

Les faits faciles à reconnaître (série du bac, moyenne) sont extraits par règles et
priment sur le modèle ; les valeurs incohérentes proposées par le modèle sont écartées.
"""

import re

from orientai.ai.funnel.models import ProfileUpdate

_SERIE_RE = re.compile(
    r"\b(?:bac(?:calaur[ée]at)?|s[ée]rie)\s+(?:s[ée]rie\s+)?([ACDEFG])(\d?)(?![\w+])",
    re.IGNORECASE,
)
_MOYENNE_RE = re.compile(
    r"(\d{1,2}(?:[.,]\d{1,2})?)\s*(?:/\s*20|sur\s*20|de\s+moyenne)"
    r"|moyenne\s+(?:de\s+)?(\d{1,2}(?:[.,]\d{1,2})?)",
    re.IGNORECASE,
)
# Un niveau visé valide : « Bac+3 », « licence », « master », « doctorat », « BTS »…
_NIVEAU_RE = re.compile(r"\+\s*\d|licence|master|doctorat|bts|dut|ing[ée]nieur", re.IGNORECASE)


def extract_facts(message: str) -> ProfileUpdate:
    update = ProfileUpdate()
    if serie := _SERIE_RE.search(message):
        update.serie = (serie.group(1) + serie.group(2)).upper()
    if moyenne := _MOYENNE_RE.search(message):
        value = (moyenne.group(1) or moyenne.group(2)).replace(",", ".")
        if 0 <= float(value) <= 20:
            update.moyenne = f"{value}/20"
    return update


def validate_update(proposed: ProfileUpdate, message: str) -> ProfileUpdate:
    """Corrige la proposition du LLM avec les faits extraits par règles."""
    data = proposed.model_dump()
    if data.get("niveau_vise") and not _NIVEAU_RE.search(data["niveau_vise"]):
        data["niveau_vise"] = None  # ex. « bac D » rangé à tort dans le niveau visé
    if data.get("serie"):
        serie = str(data["serie"]).upper().replace("SÉRIE", "").replace("BAC", "").strip()
        data["serie"] = serie if re.fullmatch(r"[ACDEFG]\d?|PRO\w*", serie) else None
    facts = extract_facts(message).model_dump(exclude_none=True)
    return ProfileUpdate.model_validate(data | facts)
