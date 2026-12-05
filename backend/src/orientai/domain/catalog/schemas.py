"""Contrats d'API et format du jeu de données du catalogue."""

import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from orientai.domain.catalog.models import AccessMode, InstitutionType, ProgramLevel

# --- Lecture (API) -----------------------------------------------------------


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    url: str | None
    publisher: str | None
    consulted_on: date


class Freshness(BaseModel):
    verified_on: date
    stale: bool = Field(description="Vérification trop ancienne : à confirmer auprès de la source")


class ProgramRead(BaseModel):
    id: uuid.UUID
    name: str
    level: ProgramLevel
    domain: str
    duration_years: int | None
    access_mode: AccessMode
    series: list[str]
    admission_notes: str | None
    careers: list[str]
    institution_slug: str
    institution_name: str
    source: SourceRead
    freshness: Freshness


class InstitutionSummary(BaseModel):
    slug: str
    name: str
    acronym: str | None
    type: InstitutionType
    country: str
    region: str | None
    city: str | None
    cities: list[str] = Field(description="Villes de la fiche (réseau d'écoles : plusieurs)")
    program_count: int
    freshness: Freshness


class InstitutionDetail(InstitutionSummary):
    website: str | None
    description: str | None
    valid_from: date | None
    valid_until: date | None
    source: SourceRead
    programs: list[ProgramRead]


# --- Jeu de données (knowledge_base/datasets/catalog/*.yaml) ------------------

Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)]


class SourceEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: Slug
    title: str
    url: HttpUrl | None = None
    publisher: str | None = None
    consulted_on: date


class ProgramEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    level: ProgramLevel
    domain: str
    duration_years: int | None = None
    access_mode: AccessMode = AccessMode.NON_PRECISE
    series: list[Annotated[str, Field(pattern=r"^([ACDEFG]\d?|PRO)$")]] = []
    admission_notes: str | None = None
    careers: list[str] = []
    source: Slug | None = None  # par défaut : source de l'établissement


class InstitutionEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: Slug
    name: str
    acronym: str | None = None
    type: InstitutionType
    country: str
    region: str | None = None
    city: str | None = None
    cities: list[str] = []  # par défaut : [city]
    website: HttpUrl | None = None
    description: str | None = None
    source: Slug
    verified_on: date
    valid_from: date | None = None
    valid_until: date | None = None
    programs: list[ProgramEntry] = []


class CatalogDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sources: list[SourceEntry] = []
    institutions: list[InstitutionEntry] = []
