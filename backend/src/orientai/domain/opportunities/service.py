"""Cas d'usage des opportunités : recherche, éligibilité, suivi, import du jeu de données.

L'éligibilité est calculée par des règles, jamais par le LLM : seuls les critères que
le profil permet de vérifier sont tranchés, les autres sont rendus « à confirmer ».
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.core.errors import NotFoundError
from orientai.domain.catalog.models import Institution, ProgramLevel
from orientai.domain.catalog.repository import DEFAULT_PAGE, Page
from orientai.domain.catalog.schemas import SourceRead
from orientai.domain.catalog.service import freshness, upsert_sources
from orientai.domain.opportunities.models import (
    Opportunity,
    OpportunityKind,
    SavedOpportunity,
)
from orientai.domain.opportunities.repository import OpportunityRepository
from orientai.domain.opportunities.schemas import (
    Criteria,
    Eligibility,
    EligibilityStatus,
    KeyDate,
    OpportunityDataset,
    OpportunityDetail,
    OpportunitySummary,
    SavedOpportunityRead,
    SaveRequest,
)
from orientai.domain.profiles.models import StudentProfile
from orientai.domain.users.models import Role, User


class OpportunityDatasetError(ValueError):
    """Jeu de données incohérent (source ou établissement inconnu, doublon…)."""


@dataclass(frozen=True)
class ImportReport:
    sources: int
    opportunities: int


def load_dataset(directory: Path) -> OpportunityDataset:
    merged = OpportunityDataset()
    for path in sorted(directory.glob("*.yaml")):
        part = OpportunityDataset.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        merged.sources += part.sources
        merged.opportunities += part.opportunities
    keys = [s.key for s in merged.sources]
    if duplicates := {k for k in keys if keys.count(k) > 1}:
        raise OpportunityDatasetError(f"Sources en double : {sorted(duplicates)}")
    slugs = [o.slug for o in merged.opportunities]
    if duplicates := {s for s in slugs if slugs.count(s) > 1}:
        raise OpportunityDatasetError(f"Opportunités en double : {sorted(duplicates)}")
    # Les sources peuvent aussi venir du catalogue déjà importé : vérifié à l'import.
    return merged


# --- Éligibilité -------------------------------------------------------------------


def _serie_admitted(serie: str, admitted: list[str]) -> bool:
    # « F » dans la source couvre les séries F1, F2… ; « F3 » ne couvre que F3.
    return any(serie == s or (len(s) == 1 and serie.startswith(s)) for s in admitted)


def _note(value: Decimal) -> str:
    """Note à la française, sans zéros inutiles : 14.00 -> « 14 », 12.50 -> « 12,5 »."""
    return f"{value.normalize():f}".replace(".", ",")


def assess(
    opportunity: Opportunity, profile: StudentProfile, today: date | None = None
) -> Eligibility:
    today = today or date.today()
    reasons: list[str] = []
    missing: list[str] = []

    if opportunity.min_average is not None:
        minimum = opportunity.min_average
        if profile.moyenne is None:
            missing.append("moyenne")
        elif profile.moyenne < minimum:
            reasons.append(
                f"Moyenne minimale de {_note(minimum)}/20 (la tienne : {_note(profile.moyenne)})"
            )
    if opportunity.series:
        if profile.serie is None:
            missing.append("serie")
        elif not _serie_admitted(profile.serie, opportunity.series):
            reasons.append(f"Séries admises : {', '.join(opportunity.series)}")
    if opportunity.current_year_bac:
        if profile.annee_bac is None:
            missing.append("annee_bac")
        elif profile.annee_bac != today.year:
            reasons.append("Réservée aux bacheliers de l'année en cours")

    to_confirm: list[str] = []
    if opportunity.max_age is not None:
        to_confirm.append(f"Âge maximum : {opportunity.max_age} ans")
    if opportunity.nationalities:
        to_confirm.append(f"Nationalité : {', '.join(opportunity.nationalities)}")
    to_confirm += opportunity.other_conditions

    if reasons:
        status = EligibilityStatus.NON_ELIGIBLE
    elif missing:
        status = EligibilityStatus.INCOMPLET
    else:
        status = EligibilityStatus.ELIGIBLE
    return Eligibility(status=status, reasons=reasons, missing=missing, to_confirm=to_confirm)


class OpportunityService:
    def __init__(self, session: AsyncSession, *, stale_after_days: int = 365) -> None:
        self._session = session
        self._repo = OpportunityRepository(session)
        self._stale_after = timedelta(days=stale_after_days)

    # --- Lecture -------------------------------------------------------------

    async def profile_for(self, user: User) -> StudentProfile | None:
        """Profil servant au calcul d'éligibilité (bacheliers seulement)."""
        if not user.has_role(Role.BACHELIER):
            return None
        return await self._session.get(StudentProfile, user.id)

    def summary(
        self, opportunity: Opportunity, profile: StudentProfile | None = None
    ) -> OpportunitySummary:
        today = date.today()
        key_date = (
            KeyDate(
                date=opportunity.key_date,
                label=opportunity.key_date_label,
                passed=opportunity.key_date < today,
            )
            if opportunity.key_date
            else None
        )
        return OpportunitySummary(
            slug=opportunity.slug,
            kind=opportunity.kind,
            title=opportunity.title,
            provider=opportunity.provider,
            destination=opportunity.destination,
            levels=[ProgramLevel(level) for level in opportunity.levels],
            key_date=key_date,
            freshness=freshness(opportunity.verified_on, self._stale_after, today),
            eligibility=assess(opportunity, profile, today) if profile else None,
        )

    def detail(
        self, opportunity: Opportunity, profile: StudentProfile | None = None
    ) -> OpportunityDetail:
        return OpportunityDetail(
            **self.summary(opportunity, profile).model_dump(),
            institution_slug=opportunity.institution.slug if opportunity.institution else None,
            description=opportunity.description,
            coverage=opportunity.coverage,
            procedure=opportunity.procedure,
            url=opportunity.url,
            calendar_note=opportunity.calendar_note,
            criteria=Criteria(
                min_average=opportunity.min_average,
                series=list(opportunity.series),
                current_year_bac=opportunity.current_year_bac,
                max_age=opportunity.max_age,
                nationalities=list(opportunity.nationalities),
                other_conditions=list(opportunity.other_conditions),
            ),
            source=SourceRead.model_validate(opportunity.source),
        )

    async def search(
        self,
        *,
        kind: OpportunityKind | None = None,
        destination: str | None = None,
        level: ProgramLevel | None = None,
        serie: str | None = None,
        q: str | None = None,
        upcoming: bool = False,
        page: Page = DEFAULT_PAGE,
    ) -> list[Opportunity]:
        return await self._repo.search(
            kind=kind,
            destination=destination,
            level=level,
            serie=serie,
            q=q,
            upcoming_from=date.today() if upcoming else None,
            page=page,
        )

    async def get(self, slug: str) -> Opportunity:
        opportunity = await self._repo.get(slug)
        if opportunity is None:
            raise NotFoundError("Opportunité introuvable")
        return opportunity

    # --- Suivi par le bachelier ------------------------------------------------

    def saved_read(
        self, saved: SavedOpportunity, profile: StudentProfile | None
    ) -> SavedOpportunityRead:
        return SavedOpportunityRead(
            opportunity=self.summary(saved.opportunity, profile),
            status=saved.status,
            notes=saved.notes,
            saved_at=saved.created_at,
            updated_at=saved.updated_at,
        )

    async def saved_for(self, user: User) -> list[SavedOpportunity]:
        return await self._repo.saved_for(user.id)

    async def save(self, user: User, slug: str, data: SaveRequest) -> SavedOpportunity:
        opportunity = await self.get(slug)
        saved = await self._repo.get_saved(user.id, opportunity.id)
        if saved is None:
            saved = SavedOpportunity(user_id=user.id, opportunity=opportunity)
            self._repo.add(saved)
        saved.status = data.status
        saved.notes = data.notes
        await self._session.commit()
        await self._session.refresh(saved)
        return saved

    async def unsave(self, user: User, slug: str) -> None:
        opportunity = await self.get(slug)
        saved = await self._repo.get_saved(user.id, opportunity.id)
        if saved is None:
            raise NotFoundError("Opportunité non suivie")
        await self._repo.delete(saved)
        await self._session.commit()

    # --- Import --------------------------------------------------------------

    async def import_dataset(self, dataset: OpportunityDataset) -> ImportReport:
        sources = await upsert_sources(self._session, dataset.sources)
        institutions = {
            i.slug: i
            for i in await self._session.scalars(
                select(Institution).where(
                    Institution.slug.in_(
                        {o.institution for o in dataset.opportunities if o.institution}
                    )
                )
            )
        }
        existing = await self._repo.all_by_slug()
        for entry in dataset.opportunities:
            if entry.source not in sources:
                raise OpportunityDatasetError(f"{entry.slug} : source inconnue « {entry.source} »")
            if entry.institution and entry.institution not in institutions:
                raise OpportunityDatasetError(
                    f"{entry.slug} : établissement « {entry.institution} » absent du catalogue "
                    "(lancer d'abord make seed-catalog)"
                )
            opportunity = existing.get(entry.slug)
            if opportunity is None:
                opportunity = Opportunity(slug=entry.slug)
                self._repo.add(opportunity)
            opportunity.kind = entry.kind
            opportunity.title = entry.title
            opportunity.provider = entry.provider
            opportunity.destination = entry.destination
            opportunity.institution = institutions[entry.institution] if entry.institution else None
            opportunity.levels = [level.value for level in entry.levels]
            opportunity.description = entry.description
            opportunity.coverage = entry.coverage
            opportunity.procedure = entry.procedure
            opportunity.url = str(entry.url) if entry.url else None
            opportunity.calendar_note = entry.calendar_note
            opportunity.key_date = entry.key_date
            opportunity.key_date_label = entry.key_date_label
            opportunity.min_average = entry.min_average
            opportunity.series = list(entry.series)
            opportunity.current_year_bac = entry.current_year_bac
            opportunity.max_age = entry.max_age
            opportunity.nationalities = list(entry.nationalities)
            opportunity.other_conditions = list(entry.other_conditions)
            opportunity.source = sources[entry.source]
            opportunity.verified_on = entry.verified_on
        await self._session.commit()
        return ImportReport(sources=len(dataset.sources), opportunities=len(dataset.opportunities))
