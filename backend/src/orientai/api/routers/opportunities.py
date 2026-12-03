"""Bourses, concours et aides : consultation, éligibilité, suivi des candidatures."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from orientai.api.dependencies import CurrentUserDep, OpportunityServiceDep, StudentDep
from orientai.domain.catalog import ProgramLevel
from orientai.domain.catalog.repository import Page
from orientai.domain.opportunities import OpportunityKind
from orientai.domain.opportunities.schemas import (
    OpportunityDetail,
    OpportunitySummary,
    SavedOpportunityRead,
    SaveRequest,
)

router = APIRouter(prefix="/opportunities", tags=["opportunities"])

Serie = Annotated[str | None, Query(pattern=r"^([ACDEFG]\d?|PRO)$", description="Série du bac")]
Text = Annotated[str | None, Query(max_length=100)]


@router.get("")
async def search_opportunities(
    user: CurrentUserDep,
    opportunities: OpportunityServiceDep,
    kind: OpportunityKind | None = None,
    destination: Text = None,
    level: ProgramLevel | None = None,
    serie: Serie = None,
    q: Text = None,
    upcoming: Annotated[bool, Query(description="Date clé à venir uniquement")] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[OpportunitySummary]:
    profile = await opportunities.profile_for(user)
    found = await opportunities.search(
        kind=kind,
        destination=destination,
        level=level,
        serie=serie,
        q=q,
        upcoming=upcoming,
        page=Page(limit, offset),
    )
    return [opportunities.summary(o, profile) for o in found]


# Déclarée avant /{slug} : « saved » n'est pas un identifiant d'opportunité.
@router.get("/saved")
async def list_saved(
    student: StudentDep, opportunities: OpportunityServiceDep
) -> list[SavedOpportunityRead]:
    profile = await opportunities.profile_for(student)
    return [opportunities.saved_read(s, profile) for s in await opportunities.saved_for(student)]


@router.get("/{slug}")
async def read_opportunity(
    slug: str, user: CurrentUserDep, opportunities: OpportunityServiceDep
) -> OpportunityDetail:
    profile = await opportunities.profile_for(user)
    return opportunities.detail(await opportunities.get(slug), profile)


@router.put("/{slug}/save")
async def save_opportunity(
    slug: str, data: SaveRequest, student: StudentDep, opportunities: OpportunityServiceDep
) -> SavedOpportunityRead:
    saved = await opportunities.save(student, slug, data)
    return opportunities.saved_read(saved, await opportunities.profile_for(student))


@router.delete("/{slug}/save", status_code=status.HTTP_204_NO_CONTENT)
async def unsave_opportunity(
    slug: str, student: StudentDep, opportunities: OpportunityServiceDep
) -> None:
    await opportunities.unsave(student, slug)
