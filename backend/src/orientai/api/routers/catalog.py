"""Catalogue des établissements et formations (consultation, utilisateurs connectés)."""

from typing import Annotated

from fastapi import APIRouter, Query

from orientai.api.dependencies import CatalogServiceDep, CurrentUserDep
from orientai.domain.catalog import InstitutionType, ProgramLevel
from orientai.domain.catalog.repository import Page
from orientai.domain.catalog.schemas import InstitutionDetail, InstitutionSummary, ProgramRead

router = APIRouter(prefix="/catalog", tags=["catalog"])

Serie = Annotated[str | None, Query(pattern=r"^([ACDEFG]\d?|PRO)$", description="Série du bac")]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Text = Annotated[str | None, Query(max_length=100)]


@router.get("/institutions")
async def search_institutions(
    _: CurrentUserDep,
    catalog: CatalogServiceDep,
    country: Text = None,
    region: Text = None,
    city: Text = None,
    type: InstitutionType | None = None,
    q: Text = None,
    serie: Serie = None,
    with_programs: Annotated[
        bool, Query(description="Seulement les établissements dont les formations sont connues")
    ] = False,
    limit: Limit = 20,
    offset: Offset = 0,
) -> list[InstitutionSummary]:
    institutions = await catalog.search_institutions(
        country=country,
        region=region,
        city=city,
        type_=type,
        q=q,
        serie=serie,
        with_programs=with_programs,
        page=Page(limit, offset),
    )
    return [catalog.institution_summary(i) for i in institutions]


@router.get("/cities")
async def list_cities(
    _: CurrentUserDep, catalog: CatalogServiceDep, country: Text = None
) -> list[str]:
    """Villes des établissements (filtre « ville » du catalogue)."""
    return await catalog.list_cities(country)


@router.get("/regions")
async def list_regions(
    _: CurrentUserDep, catalog: CatalogServiceDep, country: Text = None
) -> list[str]:
    """Régions des établissements (filtre « région » du catalogue)."""
    return await catalog.list_regions(country)


@router.get("/institutions/{slug}")
async def read_institution(
    slug: str, _: CurrentUserDep, catalog: CatalogServiceDep
) -> InstitutionDetail:
    return catalog.institution_detail(await catalog.get_institution(slug))


@router.get("/programs")
async def search_programs(
    _: CurrentUserDep,
    catalog: CatalogServiceDep,
    serie: Serie = None,
    level: ProgramLevel | None = None,
    domain: Text = None,
    country: Text = None,
    q: Text = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> list[ProgramRead]:
    programs = await catalog.search_programs(
        serie=serie, level=level, domain=domain, country=country, q=q, page=Page(limit, offset)
    )
    return [catalog.program_read(p) for p in programs]
