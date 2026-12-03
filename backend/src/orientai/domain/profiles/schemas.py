"""Contrats d'API des profils.

Mise à jour partielle (PATCH) : seuls les champs envoyés sont modifiés ; envoyer
`null` efface une valeur.
"""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from orientai.domain.profiles.models import Aisance, LienParental

# Séries du bac nigérien : A (A4, A8…), C, D, E, F (F1…), G (G1…), et bac professionnel.
_SERIE_RE = re.compile(r"[ACDEFG]\d?|PRO")


def _normalize_serie(value: str) -> str:
    serie = value.strip().upper().removeprefix("SÉRIE").removeprefix("SERIE").strip()
    if not _SERIE_RE.fullmatch(serie):
        raise ValueError(
            "Série inconnue (attendu : A, C, D, E, F, G, éventuellement suivie "
            "d'un chiffre, ou PRO)"
        )
    return serie


def _clean_list(values: list[str]) -> list[str]:
    """Supprime les doublons et les entrées vides, en gardant l'ordre."""
    return list(dict.fromkeys(v.strip() for v in values if v.strip()))


Serie = Annotated[str, AfterValidator(_normalize_serie)]
Note = Annotated[Decimal, Field(ge=0, le=20, max_digits=4, decimal_places=2)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
# Dans une liste, les entrées vides sont ignorées plutôt que refusées.
Labels = Annotated[
    list[Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]],
    Field(max_length=20),
    AfterValidator(_clean_list),
]
AnneeBac = Annotated[int, Field(ge=2000, le=date.today().year + 1)]


class SchoolResultIn(BaseModel):
    matiere: Label
    note: Note


class SchoolResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    matiere: str
    note: Decimal


class StudentProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    serie: Serie | None = None
    annee_bac: AnneeBac | None = None
    moyenne: Note | None = None
    matieres_preferees: Labels | None = None
    centres_interet: Labels | None = None
    aisance_maths: Aisance | None = None
    aisance_expression: Aisance | None = None
    niveau_vise: Annotated[str, Field(max_length=20)] | None = None
    filiere: Annotated[str, Field(max_length=120)] | None = None
    type_formation: Annotated[str, Field(max_length=120)] | None = None
    destination: Annotated[str, Field(max_length=80)] | None = None
    pays_envisages: Labels | None = None
    budget_mensuel_fcfa: Annotated[int, Field(ge=0, le=10_000_000)] | None = None


class StudentProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    serie: str | None
    annee_bac: int | None
    moyenne: Decimal | None
    matieres_preferees: list[str]
    centres_interet: list[str]
    aisance_maths: Aisance | None
    aisance_expression: Aisance | None
    niveau_vise: str | None
    filiere: str | None
    type_formation: str | None
    destination: str | None
    pays_envisages: list[str]
    budget_mensuel_fcfa: int | None
    resultats: list[SchoolResultRead]
    completion: int = Field(description="Pourcentage des informations clés renseignées")


class ParentProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lien: LienParental | None = None


class ParentProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lien: LienParental | None
