"""Requêtes du catalogue (filtres portables PostgreSQL / SQLite)."""

import json
import unicodedata
from dataclasses import dataclass

from sqlalchemy import Select, String, cast, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.domain.catalog.models import (
    Institution,
    InstitutionType,
    Program,
    ProgramLevel,
    Source,
)


@dataclass(frozen=True)
class Page:
    limit: int = 20
    offset: int = 0


DEFAULT_PAGE = Page()


def _series_contains(serie: str):  # type: ignore[no-untyped-def]
    # Liste JSON comparée sous forme de texte : '"D"' ne correspond ni à "D1" ni à "AD".
    return cast(Program.series, String).like(f'%"{serie}"%')


def _list_contains(column, value: str):  # type: ignore[no-untyped-def]
    # Liste JSON comparée sous forme de texte, accents échappés (« F\u00e8s », écrit par
    # SQLAlchemy) ou non (« Fès », écrit par SQL) ; '"Fès"' ne correspond pas à "Fès-Saïss".
    text = func.lower(cast(column, String))
    forms = {json.dumps(value).lower(), json.dumps(value, ensure_ascii=False).lower()}
    return or_(*(text.like(f"%{_escape_like(form)}%", escape="\\") for form in forms))


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _sort_key(name: str) -> str:
    # Ordre alphabétique sans accents : « Fès » entre « El Jadida » et « Guelmim ».
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()


def _search(term: str, *columns):  # type: ignore[no-untyped-def]
    # Les jokers SQL saisis par l'utilisateur (% et _) sont cherchés littéralement.
    pattern = f"%{_escape_like(term.strip())}%"
    return or_(*(column.ilike(pattern, escape="\\") for column in columns))


class CatalogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- Établissements ------------------------------------------------------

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
        query: Select[tuple[Institution]] = select(Institution)
        has_programs = exists().where(Program.institution_id == Institution.id)
        if with_programs:
            query = query.where(has_programs)
        if country:
            query = query.where(func.lower(Institution.country) == country.lower())
        if region:
            query = query.where(func.lower(Institution.region) == region.lower())
        if city:
            query = query.where(
                or_(
                    func.lower(Institution.city) == city.lower(),
                    _list_contains(Institution.cities, city),
                )
            )
        if type_:
            query = query.where(Institution.type == type_)
        if q:
            # La ville peut figurer dans la description (fiche regroupant plusieurs villes).
            query = query.where(
                _search(
                    q,
                    Institution.name,
                    Institution.acronym,
                    Institution.city,
                    Institution.description,
                )
            )
        if serie:
            query = query.where(
                Institution.id.in_(select(Program.institution_id).where(_series_contains(serie)))
            )
        # Établissements documentés (formations connues) d'abord, puis tri par slug (ASCII) :
        # ordre identique quelle que soit la collation de la base.
        query = (
            query.order_by(has_programs.desc(), Institution.slug)
            .limit(page.limit)
            .offset(page.offset)
        )
        return list(await self._session.scalars(query))

    async def list_cities(self, country: str | None = None) -> list[str]:
        """Villes distinctes des fiches (filtre du catalogue)."""
        query = select(Institution.cities)
        if country:
            query = query.where(func.lower(Institution.country) == country.lower())
        names = {city for cities in await self._session.scalars(query) for city in cities or []}
        return sorted(names, key=_sort_key)

    async def list_regions(self, country: str | None = None) -> list[str]:
        """Régions distinctes des fiches (filtre du catalogue)."""
        query = select(Institution.region).where(Institution.region.is_not(None)).distinct()
        if country:
            query = query.where(func.lower(Institution.country) == country.lower())
        return sorted((r for r in await self._session.scalars(query) if r), key=_sort_key)

    async def get_institution(self, slug: str) -> Institution | None:
        return await self._session.scalar(select(Institution).where(Institution.slug == slug))

    # --- Formations ----------------------------------------------------------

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
        query = select(Program).join(Program.institution)
        if serie:
            query = query.where(_series_contains(serie))
        if level:
            query = query.where(Program.level == level)
        if domain:
            query = query.where(_search(domain, Program.domain))
        if country:
            query = query.where(func.lower(Institution.country) == country.lower())
        if q:
            query = query.where(_search(q, Program.name, Program.domain, Institution.name))
        query = query.order_by(Program.domain, Program.name).limit(page.limit).offset(page.offset)
        return list((await self._session.scalars(query)).unique())

    # --- Import --------------------------------------------------------------

    async def sources_by_key(self) -> dict[str, Source]:
        return {s.key: s for s in await self._session.scalars(select(Source))}

    async def institutions_by_slug(self) -> dict[str, Institution]:
        return {i.slug: i for i in await self._session.scalars(select(Institution))}

    def add(self, item: Source | Institution | Program) -> None:
        self._session.add(item)
