"""Opportunités (bourses, concours, aides) et suivi des candidatures du bachelier.

Les critères d'éligibilité sont portés par l'opportunité : ceux que le profil permet
de vérifier (moyenne, série, année du bac) sont évalués par des règles ; les autres
(âge, nationalité, conditions particulières) sont restitués « à confirmer ».
"""

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from orientai.db.base import Base, TimestampMixin
from orientai.domain.catalog.models import Institution, Source


def _enum(enum_cls: type[StrEnum]) -> Enum:
    return Enum(
        enum_cls, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e]
    )


class OpportunityKind(StrEnum):
    BOURSE = "bourse"
    CONCOURS = "concours"
    AIDE = "aide"


class ApplicationStatus(StrEnum):
    INTERESSE = "interesse"
    EN_PREPARATION = "en_preparation"
    DEPOSEE = "deposee"
    ACCEPTEE = "acceptee"
    REFUSEE = "refusee"


class Opportunity(TimestampMixin, Base):
    __tablename__ = "opportunities"
    __table_args__ = (
        CheckConstraint(
            "min_average IS NULL OR (min_average >= 0 AND min_average <= 20)", name="min_average"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    kind: Mapped[OpportunityKind] = mapped_column(_enum(OpportunityKind), index=True)
    title: Mapped[str] = mapped_column(String(255))
    provider: Mapped[str] = mapped_column(String(255))  # organisme
    # Pays d'études ; NULL = toutes destinations (ex. bourse d'excellence ANAB).
    destination: Mapped[str | None] = mapped_column(String(80), default=None, index=True)
    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("institutions.id", ondelete="SET NULL"), default=None
    )
    levels: Mapped[list[str]] = mapped_column(JSON, default=list)  # vide = non précisé
    description: Mapped[str | None] = mapped_column(Text, default=None)
    coverage: Mapped[str | None] = mapped_column(Text, default=None)  # prise en charge
    procedure: Mapped[str | None] = mapped_column(Text, default=None)
    url: Mapped[str | None] = mapped_column(String(500), default=None)
    # Calendrier : texte de la source + date clé du dernier cycle publié, si connue.
    calendar_note: Mapped[str | None] = mapped_column(Text, default=None)
    key_date: Mapped[date | None] = mapped_column(Date, default=None, index=True)
    key_date_label: Mapped[str | None] = mapped_column(String(120), default=None)

    # --- Critères d'éligibilité -------------------------------------------
    min_average: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), default=None)
    series: Mapped[list[str]] = mapped_column(JSON, default=list)  # vide = toutes / non précisé
    current_year_bac: Mapped[bool] = mapped_column(Boolean, default=False)
    max_age: Mapped[int | None] = mapped_column(Integer, default=None)
    nationalities: Mapped[list[str]] = mapped_column(JSON, default=list)  # vide = toutes
    other_conditions: Mapped[list[str]] = mapped_column(JSON, default=list)

    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id"))
    verified_on: Mapped[date] = mapped_column(Date)

    source: Mapped[Source] = relationship(lazy="joined")
    institution: Mapped[Institution | None] = relationship(lazy="joined")


class SavedOpportunity(TimestampMixin, Base):
    """Opportunité suivie par un bachelier, avec l'état de sa candidature."""

    __tablename__ = "saved_opportunities"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    opportunity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        _enum(ApplicationStatus), default=ApplicationStatus.INTERESSE
    )
    notes: Mapped[str | None] = mapped_column(Text, default=None)

    opportunity: Mapped[Opportunity] = relationship(lazy="joined")
