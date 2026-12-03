"""Budget étudiant mensuel indicatif par ville (dataset curé, daté, sourcé).

Ce sont des ESTIMATIONS, présentées comme telles, à vérifier auprès des sources officielles.
"""

import json
from pathlib import Path

from pydantic import BaseModel, TypeAdapter

from orientai.ai.tools.base import ToolError
from orientai.core.text import strip_accents


class CostOfLiving(BaseModel):
    city: str
    country: str
    currency: str
    monthly_total: str
    breakdown: dict[str, str]
    note: str = ""
    source: str
    date: str

    def render(self) -> str:
        lines = "\n".join(f"  - {item} : {amount}" for item, amount in self.breakdown.items())
        return (
            f"Coût de vie étudiant — {self.city} ({self.country})\n"
            f"Budget mensuel indicatif : {self.monthly_total} {self.currency}\n{lines}\n"
            f"Note : {self.note}\n"
            f"ESTIMATION indicative — source : {self.source} (mise à jour {self.date})."
        )


class CostOfLivingDataset:
    def __init__(self, entries: list[CostOfLiving]) -> None:
        self._entries = entries

    @classmethod
    def from_file(cls, path: Path) -> "CostOfLivingDataset":
        if not path.exists():
            return cls([])
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(TypeAdapter(list[CostOfLiving]).validate_python(raw))

    @property
    def places(self) -> list[str]:
        return sorted({e.city for e in self._entries})

    def lookup(self, place: str) -> list[CostOfLiving]:
        """Cherche d'abord une ville, puis un pays (toutes ses villes)."""
        if not self._entries:
            raise ToolError("Données de coût de la vie indisponibles. Ne devine pas de montants.")
        query = strip_accents(place).strip()
        if not query:
            raise ToolError(
                f"Précise une ville ou un pays. Disponibles : {', '.join(self.places)}."
            )
        for field in ("city", "country"):
            matches = [e for e in self._entries if query in strip_accents(getattr(e, field))]
            if matches:
                return matches
        raise ToolError(
            f"Pas de données de coût de la vie pour « {place} ». "
            f"Disponibles : {', '.join(self.places)}. Ne devine pas de montants."
        )
