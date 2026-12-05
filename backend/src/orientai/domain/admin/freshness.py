"""Fraîcheur des fiches, lue dans les fichiers de référence (YAML et metadata.yaml).

Les YAML de knowledge_base/ font foi : ce rapport désigne, pour chaque fiche, le
fichier à mettre à jour après vérification auprès de la source.
"""

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import ValidationError

from orientai.domain.catalog.schemas import CatalogDataset
from orientai.domain.opportunities.schemas import OpportunityDataset
from orientai.rag.sources import METADATA_FILE


class ItemKind(StrEnum):
    ETABLISSEMENT = "etablissement"
    OPPORTUNITE = "opportunite"
    SOURCE = "source"
    DOCUMENT = "document"  # fiche ou PDF de la base de connaissances (metadata.yaml)


class FreshnessStatus(StrEnum):
    A_VERIFIER = "a_verifier"  # vérification plus ancienne que le seuil
    BIENTOT = "bientot"  # le deviendra dans moins de `warn_days` jours
    OK = "ok"


@dataclass(frozen=True)
class FreshnessItem:
    kind: ItemKind
    key: str
    name: str
    verified_on: date
    age_days: int
    status: FreshnessStatus
    file: str  # chemin relatif à knowledge_base/
    url: str | None = None


@dataclass
class FreshnessScan:
    items: list[FreshnessItem]
    errors: list[str]  # fichiers illisibles ou invalides


_DOC_DATE = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?$")


def _doc_date(value: str) -> date | None:
    match = _DOC_DATE.match(value.strip())
    if not match:
        return None
    year, month, day = match.groups()
    return date(int(year), int(month), int(day or 1))


def files_hash(paths: list[Path]) -> str:
    """Empreinte du contenu d'un ensemble de fichiers (ordre indifférent)."""
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def dataset_files(directory: Path) -> list[Path]:
    return sorted(directory.glob("*.yaml"))


class FreshnessScanner:
    def __init__(
        self,
        knowledge_base_dir: Path,
        catalog_dir: Path,
        opportunities_dir: Path,
        *,
        stale_after_days: int,
        warn_days: int,
        today: date | None = None,
    ) -> None:
        self._kb = knowledge_base_dir
        self._catalog = catalog_dir
        self._opportunities = opportunities_dir
        self._stale_after = stale_after_days
        self._warn = warn_days
        self._today = today or date.today()

    def _item(
        self, kind: ItemKind, key: str, name: str, verified_on: date, path: Path, url: str | None
    ) -> FreshnessItem:
        age = (self._today - verified_on).days
        if age > self._stale_after:
            status = FreshnessStatus.A_VERIFIER
        elif age > self._stale_after - self._warn:
            status = FreshnessStatus.BIENTOT
        else:
            status = FreshnessStatus.OK
        try:
            relative = path.relative_to(self._kb).as_posix()
        except ValueError:
            relative = path.as_posix()
        return FreshnessItem(kind, key, name, verified_on, age, status, relative, url)

    def scan(self) -> FreshnessScan:
        items: list[FreshnessItem] = []
        errors: list[str] = []
        for path in dataset_files(self._catalog):
            try:
                data = CatalogDataset.model_validate(yaml.safe_load(path.read_text("utf-8")))
            except (yaml.YAMLError, ValidationError) as exc:
                errors.append(f"{path.name} : {exc}")
                continue
            for s in data.sources:
                url = str(s.url) if s.url else None
                items.append(self._item(ItemKind.SOURCE, s.key, s.title, s.consulted_on, path, url))
            for i in data.institutions:
                url = str(i.website) if i.website else None
                name = f"{i.name} ({i.acronym})" if i.acronym else i.name
                items.append(
                    self._item(ItemKind.ETABLISSEMENT, i.slug, name, i.verified_on, path, url)
                )
        for path in dataset_files(self._opportunities):
            try:
                opp = OpportunityDataset.model_validate(yaml.safe_load(path.read_text("utf-8")))
            except (yaml.YAMLError, ValidationError) as exc:
                errors.append(f"{path.name} : {exc}")
                continue
            for s in opp.sources:
                url = str(s.url) if s.url else None
                items.append(self._item(ItemKind.SOURCE, s.key, s.title, s.consulted_on, path, url))
            for o in opp.opportunities:
                url = str(o.url) if o.url else None
                items.append(
                    self._item(ItemKind.OPPORTUNITE, o.slug, o.title, o.verified_on, path, url)
                )
        meta = self._kb / METADATA_FILE
        try:
            documents = (yaml.safe_load(meta.read_text("utf-8")) or {}).get("sources") or []
        except (OSError, yaml.YAMLError) as exc:
            errors.append(f"{METADATA_FILE} : {exc}")
            documents = []
        for doc in documents:
            day = _doc_date(str(doc.get("date", "")))
            if day is None:
                errors.append(f"{METADATA_FILE} : date illisible pour {doc.get('file')}")
                continue
            file = str(doc.get("file"))
            source = str(doc.get("source", ""))
            url = source if source.startswith("http") else None
            items.append(self._item(ItemKind.DOCUMENT, file, Path(file).name, day, meta, url))
        return FreshnessScan(items, errors)


URGENCY = {FreshnessStatus.A_VERIFIER: 0, FreshnessStatus.BIENTOT: 1, FreshnessStatus.OK: 2}


def by_urgency(items: list[FreshnessItem]) -> list[FreshnessItem]:
    """Les plus urgentes d'abord, puis les plus anciennes."""
    return sorted(items, key=lambda i: (URGENCY[i.status], -i.age_days, i.key))
