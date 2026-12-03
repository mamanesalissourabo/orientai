"""Contrats d'API et format du jeu de données des opportunités."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from orientai.domain.catalog.models import ProgramLevel
from orientai.domain.catalog.schemas import Freshness, Slug, SourceEntry, SourceRead
from orientai.domain.opportunities.models import ApplicationStatus, OpportunityKind

SerieCode = Annotated[str, Field(pattern=r"^([ACDEFG]\d?|PRO)$")]

# --- Éligibilité ---------------------------------------------------------------


class EligibilityStatus(StrEnum):
    ELIGIBLE = "eligible"  # critères vérifiables remplis (voir to_confirm)
    NON_ELIGIBLE = "non_eligible"
    INCOMPLET = "incomplet"  # profil insuffisant pour conclure


class Eligibility(BaseModel):
    status: EligibilityStatus
    reasons: list[str] = Field(description="Critères non remplis")
    missing: list[str] = Field(description="Informations du profil à compléter")
    to_confirm: list[str] = Field(description="Conditions non vérifiables automatiquement")


# --- Lecture (API) ---------------------------------------------------------------


class Criteria(BaseModel):
    min_average: Decimal | None
    series: list[str]
    current_year_bac: bool
    max_age: int | None
    nationalities: list[str]
    other_conditions: list[str]


class KeyDate(BaseModel):
    date: date
    label: str | None
    passed: bool


class OpportunitySummary(BaseModel):
    slug: str
    kind: OpportunityKind
    title: str
    provider: str
    destination: str | None
    levels: list[ProgramLevel]
    key_date: KeyDate | None
    freshness: Freshness
    eligibility: Eligibility | None = Field(
        None, description="Calculée pour un bachelier d'après son profil"
    )


class OpportunityDetail(OpportunitySummary):
    institution_slug: str | None
    description: str | None
    coverage: str | None
    procedure: str | None
    url: str | None
    calendar_note: str | None
    criteria: Criteria
    source: SourceRead


class SaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ApplicationStatus = ApplicationStatus.INTERESSE
    notes: Annotated[str, Field(max_length=2000)] | None = None


class SavedOpportunityRead(BaseModel):
    opportunity: OpportunitySummary
    status: ApplicationStatus
    notes: str | None
    saved_at: datetime
    updated_at: datetime


# --- Jeu de données (knowledge_base/datasets/opportunities/*.yaml) ------------------


class OpportunityEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: Slug
    kind: OpportunityKind
    title: str
    provider: str
    destination: str | None = None
    institution: Slug | None = None  # slug du catalogue (concours d'une école)
    levels: list[ProgramLevel] = []
    description: str | None = None
    coverage: str | None = None
    procedure: str | None = None
    url: HttpUrl | None = None
    calendar_note: str | None = None
    key_date: date | None = None
    key_date_label: str | None = None
    min_average: Annotated[Decimal, Field(ge=0, le=20)] | None = None
    series: list[SerieCode] = []
    current_year_bac: bool = False
    max_age: Annotated[int, Field(gt=0, lt=100)] | None = None
    nationalities: list[str] = []
    other_conditions: list[str] = []
    source: Slug
    verified_on: date


class OpportunityDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sources: list[SourceEntry] = []
    opportunities: list[OpportunityEntry] = []
