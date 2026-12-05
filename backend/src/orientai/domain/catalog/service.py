"""Cas d'usage du catalogue : recherche, fiche détaillée, import du jeu de données.

Le jeu de données YAML (knowledge_base/datasets/catalog/) est la source de vérité,
comme metadata.yaml pour le RAG : l'import est idempotent (mise à jour par clé/slug)
et remplace les formations d'un établissement par celles du fichier.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import yaml
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.core.errors import NotFoundError
from orientai.domain.catalog.models import (
    Institution,
    InstitutionType,
    Program,
    ProgramLevel,
    Source,
)
from orientai.domain.catalog.repository import DEFAULT_PAGE, CatalogRepository, Page
from orientai.domain.catalog.schemas import (
    CatalogDataset,
    Freshness,
    InstitutionDetail,
    InstitutionSummary,
    ProgramRead,
    SourceEntry,
    SourceRead,
)


class CatalogDatasetError(ValueError):
    """Jeu de données incohérent (source inconnue, doublon…)."""


@dataclass(frozen=True)
class ImportReport:
    sources: int
    institutions: int
    programs: int


def load_dataset(directory: Path) -> CatalogDataset:
    """Fusionne tous les fichiers YAML du dossier en un seul jeu de données validé."""
    merged = CatalogDataset()
    for path in sorted(directory.glob("*.yaml")):
        part = CatalogDataset.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        merged.sources += part.sources
        merged.institutions += part.institutions
    _check_consistency(merged)
    return merged


def _check_consistency(dataset: CatalogDataset) -> None:
    keys = [s.key for s in dataset.sources]
    if duplicates := {k for k in keys if keys.count(k) > 1}:
        raise CatalogDatasetError(f"Sources en double : {sorted(duplicates)}")
    slugs = [i.slug for i in dataset.institutions]
    if duplicates := {s for s in slugs if slugs.count(s) > 1}:
        raise CatalogDatasetError(f"Établissements en double : {sorted(duplicates)}")
    known = set(keys)
    for institution in dataset.institutions:
        used = {institution.source} | {p.source for p in institution.programs if p.source}
        if missing := used - known:
            raise CatalogDatasetError(
                f"{institution.slug} : source(s) inconnue(s) {sorted(missing)}"
            )


async def upsert_sources(session: AsyncSession, entries: list[SourceEntry]) -> dict[str, Source]:
    """Crée ou met à jour les sources par clé ; renvoie toutes les sources connues."""
    sources = await CatalogRepository(session).sources_by_key()
    for src in entries:
        source = sources.get(src.key)
        if source is None:
            source = Source(key=src.key, title=src.title, consulted_on=src.consulted_on)
            session.add(source)
            sources[src.key] = source
        source.title = src.title
        source.url = str(src.url) if src.url else None
        source.publisher = src.publisher
        source.consulted_on = src.consulted_on
    await session.flush()
    return sources


def freshness(verified_on: date, stale_after: timedelta, today: date | None = None) -> Freshness:
    today = today or date.today()
    return Freshness(verified_on=verified_on, stale=today - verified_on > stale_after)


class CatalogService:
    def __init__(self, session: AsyncSession, *, stale_after_days: int = 365) -> None:
        self._session = session
        self._repo = CatalogRepository(session)
        self._stale_after = timedelta(days=stale_after_days)

    # --- Lecture -------------------------------------------------------------

    def _freshness(self, verified_on: date, today: date | None = None) -> Freshness:
        return freshness(verified_on, self._stale_after, today)

    def program_read(self, program: Program) -> ProgramRead:
        return ProgramRead(
            id=program.id,
            name=program.name,
            level=program.level,
            domain=program.domain,
            duration_years=program.duration_years,
            access_mode=program.access_mode,
            series=list(program.series),
            admission_notes=program.admission_notes,
            careers=list(program.careers),
            institution_slug=program.institution.slug,
            institution_name=program.institution.name,
            source=SourceRead.model_validate(program.source),
            freshness=self._freshness(program.verified_on),
        )

    def institution_summary(self, institution: Institution) -> InstitutionSummary:
        return InstitutionSummary(
            slug=institution.slug,
            name=institution.name,
            acronym=institution.acronym,
            type=institution.type,
            country=institution.country,
            region=institution.region,
            city=institution.city,
            cities=list(institution.cities or []),
            program_count=len(institution.programs),
            freshness=self._freshness(institution.verified_on),
        )

    def institution_detail(self, institution: Institution) -> InstitutionDetail:
        return InstitutionDetail(
            **self.institution_summary(institution).model_dump(),
            website=institution.website,
            description=institution.description,
            valid_from=institution.valid_from,
            valid_until=institution.valid_until,
            source=SourceRead.model_validate(institution.source),
            programs=[self.program_read(p) for p in institution.programs],
        )

    async def search_institutions(
        self,
        *,
        country: str | None = None,
        region: str | None = None,
        city: str | None = None,
        type_: InstitutionType | None = None,
        q: str | None = None,
        serie: str | None = None,
        with_programs: bool = False,
        page: Page = DEFAULT_PAGE,
    ) -> list[Institution]:
        return await self._repo.search_institutions(
            country=country,
            region=region,
            city=city,
            type_=type_,
            q=q,
            serie=serie,
            with_programs=with_programs,
            page=page,
        )

    async def list_cities(self, country: str | None = None) -> list[str]:
        return await self._repo.list_cities(country)

    async def list_regions(self, country: str | None = None) -> list[str]:
        return await self._repo.list_regions(country)

    async def search_programs(
        self,
        *,
        serie: str | None = None,
        level: ProgramLevel | None = None,
        domain: str | None = None,
        country: str | None = None,
        q: str | None = None,
        page: Page = DEFAULT_PAGE,
    ) -> list[Program]:
        return await self._repo.search_programs(
            serie=serie, level=level, domain=domain, country=country, q=q, page=page
        )

    async def get_institution(self, slug: str) -> Institution:
        institution = await self._repo.get_institution(slug)
        if institution is None:
            raise NotFoundError("Établissement introuvable")
        return institution

    # --- Import --------------------------------------------------------------

    async def import_dataset(self, dataset: CatalogDataset) -> ImportReport:
        sources = await upsert_sources(self._session, dataset.sources)

        institutions = await self._repo.institutions_by_slug()
        program_count = 0
        for entry in dataset.institutions:
            institution = institutions.get(entry.slug)
            if institution is None:
                institution = Institution(slug=entry.slug, programs=[])
                self._repo.add(institution)
            institution.name = entry.name
            institution.acronym = entry.acronym
            institution.type = entry.type
            institution.country = entry.country
            institution.region = entry.region
            institution.city = entry.city
            institution.cities = list(entry.cities) or ([entry.city] if entry.city else [])
            institution.website = str(entry.website) if entry.website else None
            institution.description = entry.description
            institution.source = sources[entry.source]
            institution.verified_on = entry.verified_on
            institution.valid_from = entry.valid_from
            institution.valid_until = entry.valid_until
            # Le fichier fait foi : les formations sont remplacées en bloc.
            institution.programs = [
                Program(
                    name=p.name,
                    level=p.level,
                    domain=p.domain,
                    duration_years=p.duration_years,
                    access_mode=p.access_mode,
                    series=list(p.series),
                    admission_notes=p.admission_notes,
                    careers=list(p.careers),
                    source=sources[p.source or entry.source],
                    verified_on=entry.verified_on,
                )
                for p in entry.programs
            ]
            program_count += len(entry.programs)
        await self._session.commit()
        return ImportReport(
            sources=len(dataset.sources),
            institutions=len(dataset.institutions),
            programs=program_count,
        )
