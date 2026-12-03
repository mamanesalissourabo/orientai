"""Requêtes des opportunités (filtres portables PostgreSQL / SQLite)."""

import uuid
from datetime import date

from sqlalchemy import Select, String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from orientai.domain.catalog.models import ProgramLevel
from orientai.domain.catalog.repository import DEFAULT_PAGE, Page, _search
from orientai.domain.opportunities.models import Opportunity, OpportunityKind, SavedOpportunity


def _open_list_contains(column: InstrumentedAttribute[list[str]], value: str):  # type: ignore[no-untyped-def]
    # Liste vide = critère non restrictif ; sinon la valeur doit y figurer exactement.
    as_text = cast(column, String)
    return or_(as_text == "[]", as_text.like(f'%"{value}"%'))


class OpportunityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def search(
        self,
        *,
        kind: OpportunityKind | None = None,
        destination: str | None = None,
        level: ProgramLevel | None = None,
        serie: str | None = None,
        q: str | None = None,
        upcoming_from: date | None = None,
        page: Page = DEFAULT_PAGE,
    ) -> list[Opportunity]:
        query: Select[tuple[Opportunity]] = select(Opportunity)
        if kind:
            query = query.where(Opportunity.kind == kind)
        if destination:
            # Les opportunités valables pour toutes destinations restent proposées.
            query = query.where(
                or_(
                    Opportunity.destination.is_(None),
                    func.lower(Opportunity.destination) == destination.lower(),
                )
            )
        if level:
            query = query.where(_open_list_contains(Opportunity.levels, level.value))
        if serie:
            # Une série « F » admise couvre F1, F2… : on teste aussi la lettre seule.
            letter = serie[0]
            query = query.where(
                or_(
                    _open_list_contains(Opportunity.series, serie),
                    cast(Opportunity.series, String).like(f'%"{letter}"%'),
                )
            )
        if q:
            query = query.where(_search(q, Opportunity.title, Opportunity.provider))
        if upcoming_from:
            query = query.where(Opportunity.key_date >= upcoming_from)
        query = query.order_by(Opportunity.slug).limit(page.limit).offset(page.offset)
        return list(await self._session.scalars(query))

    async def get(self, slug: str) -> Opportunity | None:
        return await self._session.scalar(select(Opportunity).where(Opportunity.slug == slug))

    async def all_by_slug(self) -> dict[str, Opportunity]:
        return {o.slug: o for o in await self._session.scalars(select(Opportunity))}

    # --- Suivi ---------------------------------------------------------------

    async def get_saved(
        self, user_id: uuid.UUID, opportunity_id: uuid.UUID
    ) -> SavedOpportunity | None:
        return await self._session.get(SavedOpportunity, (user_id, opportunity_id))

    async def saved_for(self, user_id: uuid.UUID) -> list[SavedOpportunity]:
        query = (
            select(SavedOpportunity)
            .join(SavedOpportunity.opportunity)
            .where(SavedOpportunity.user_id == user_id)
            # Échéances les plus proches d'abord, opportunités sans date à la fin.
            .order_by(Opportunity.key_date.is_(None), Opportunity.key_date, Opportunity.slug)
        )
        return list((await self._session.scalars(query)).unique())

    def add(self, item: Opportunity | SavedOpportunity) -> None:
        self._session.add(item)

    async def delete(self, item: SavedOpportunity) -> None:
        await self._session.delete(item)
