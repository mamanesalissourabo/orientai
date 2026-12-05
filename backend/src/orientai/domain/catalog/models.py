"""Catalogue : établissements, formations et sources documentaires.

Chaque fiche porte sa source et sa date de vérification : une information non
re-vérifiée depuis trop longtemps est signalée comme « à vérifier » dans l'API.
"""

import uuid
from datetime import date
from enum import StrEnum

from sqlalchemy import JSON, Date, Enum, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from orientai.db.base import Base, TimestampMixin


def _enum(enum_cls: type[StrEnum]) -> Enum:
    return Enum(
        enum_cls, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e]
    )


class InstitutionType(StrEnum):
    PUBLIC = "public"
    PRIVE = "prive"


class ProgramLevel(StrEnum):
    BTS_DTS = "bts_dts"
    DUT = "dut"
    LICENCE = "licence"
    MASTER = "master"
    INGENIEUR = "ingenieur"
    DOCTORAT = "doctorat"
    DIPLOME_ETAT = "diplome_etat"  # diplômes d'État (santé…)
    AUTRE = "autre"


class AccessMode(StrEnum):
    CONCOURS = "concours"
    DOSSIER = "dossier"
    BAC = "bac"  # inscription sur titre du baccalauréat
    NON_PRECISE = "non_precise"


class Source(TimestampMixin, Base):
    """Source documentaire (site officiel, arrêté, liste ministérielle…)."""

    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(
        String(80), unique=True
    )  # identifiant stable du jeu de données
    title: Mapped[str] = mapped_column(String(255))
    url: Mapped[str | None] = mapped_column(String(500), default=None)
    publisher: Mapped[str | None] = mapped_column(String(255), default=None)
    consulted_on: Mapped[date] = mapped_column(Date)


class Institution(TimestampMixin, Base):
    __tablename__ = "institutions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    acronym: Mapped[str | None] = mapped_column(String(30), default=None)
    type: Mapped[InstitutionType] = mapped_column(_enum(InstitutionType))
    country: Mapped[str] = mapped_column(String(80), index=True)
    region: Mapped[str | None] = mapped_column(String(80), default=None, index=True)
    city: Mapped[str | None] = mapped_column(String(80), default=None)
    # Toutes les villes de la fiche (réseau d'écoles : plusieurs) ; sert au filtre par ville.
    cities: Mapped[list[str]] = mapped_column(JSON, default=list)
    website: Mapped[str | None] = mapped_column(String(255), default=None)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id"))
    verified_on: Mapped[date] = mapped_column(Date)  # date de vérification de la fiche
    valid_from: Mapped[date | None] = mapped_column(Date, default=None)  # agrément, ouverture
    valid_until: Mapped[date | None] = mapped_column(Date, default=None)

    source: Mapped[Source] = relationship(lazy="joined")
    programs: Mapped[list["Program"]] = relationship(
        back_populates="institution",
        cascade="all, delete-orphan",
        order_by="Program.name",
        lazy="selectin",
    )


class Program(TimestampMixin, Base):
    """Formation proposée par un établissement."""

    __tablename__ = "programs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institutions.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    level: Mapped[ProgramLevel] = mapped_column(_enum(ProgramLevel))
    domain: Mapped[str] = mapped_column(String(120), index=True)  # domaine / filière
    duration_years: Mapped[int | None] = mapped_column(Integer, default=None)
    access_mode: Mapped[AccessMode] = mapped_column(
        _enum(AccessMode), default=AccessMode.NON_PRECISE
    )
    # Séries du bac admises ; liste vide = non précisé par la source.
    series: Mapped[list[str]] = mapped_column(JSON, default=list)
    admission_notes: Mapped[str | None] = mapped_column(Text, default=None)
    careers: Mapped[list[str]] = mapped_column(JSON, default=list)  # débouchés
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id"))
    verified_on: Mapped[date] = mapped_column(Date)

    institution: Mapped[Institution] = relationship(back_populates="programs", lazy="joined")
    source: Mapped[Source] = relationship(lazy="joined")
