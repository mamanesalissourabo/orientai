"""Déclaration des sources de la base de connaissances (metadata.yaml).

metadata.yaml est la source de vérité : seuls les fichiers déclarés sont indexés,
chacun avec son type, son pays, son origine et sa date (fraîcheur, citation).
"""

from datetime import date
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from orientai.core.text import strip_accents

METADATA_FILE = "metadata.yaml"


def normalize_key(value: str) -> str:
    """Clé de filtrage tolérante : « Maroc », « maroc », « MAROC » -> « maroc »."""
    return " ".join(strip_accents(value).replace("-", " ").split())


class SourceEntry(BaseModel):
    model_config = ConfigDict(frozen=True)

    file: str
    type: str
    country: str
    source: str
    date: str = Field(description="AAAA-MM-JJ ou AAAA-MM : date de la source")

    @field_validator("date", mode="before")
    @classmethod
    def _date_as_str(cls, value: Any) -> str:
        return value.isoformat() if isinstance(value, date) else str(value)

    @property
    def payload(self) -> dict[str, str]:
        """Métadonnées stockées avec chaque segment (filtrage et citation)."""
        return {
            "file": self.file,
            "type": self.type,
            "country": self.country,
            "source": self.source,
            "date": self.date,
            "type_key": normalize_key(self.type),
            "country_key": normalize_key(self.country),
        }


class MissingSourceFilesError(FileNotFoundError):
    """Des fichiers déclarés dans metadata.yaml sont introuvables."""


def load_sources(knowledge_base_dir: Path) -> list[SourceEntry]:
    """Charge et valide les sources déclarées ; échoue si un fichier manque."""
    meta_path = knowledge_base_dir / METADATA_FILE
    if not meta_path.exists():
        raise FileNotFoundError(f"{meta_path} introuvable")
    data = yaml.safe_load(meta_path.read_text(encoding="utf-8")) or {}
    entries = [SourceEntry.model_validate(raw) for raw in data.get("sources") or []]
    missing = [e.file for e in entries if not (knowledge_base_dir / e.file).exists()]
    if missing:
        raise MissingSourceFilesError(
            "Fichier(s) déclaré(s) dans metadata.yaml mais introuvable(s) :\n  - "
            + "\n  - ".join(missing)
        )
    return entries
