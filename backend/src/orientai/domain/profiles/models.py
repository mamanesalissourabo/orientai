"""Profils : bachelier (parcours scolaire, préférences) et parent."""

import uuid
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import JSON, CheckConstraint, Enum, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from orientai.db.base import Base, TimestampMixin


def _enum(enum_cls: type[StrEnum], length: int = 20) -> Enum:
    return Enum(
        enum_cls,
        native_enum=False,
        length=length,
        values_callable=lambda e: [m.value for m in e],
    )


class Aisance(StrEnum):
    TRES_A_L_AISE = "tres_a_l_aise"
    A_L_AISE = "a_l_aise"
    PEU_A_L_AISE = "peu_a_l_aise"


class LienParental(StrEnum):
    PERE = "pere"
    MERE = "mere"
    TUTEUR = "tuteur"
    AUTRE = "autre"


class StudentProfile(TimestampMixin, Base):
    """Profil du bachelier : une ligne par compte, créée au premier accès.

    Les champs reprennent ceux du profil de l'entonnoir (`ai.funnel.StudentProfile`) :
    l'agent démarre ainsi la conversation avec ce que l'étudiant a déjà renseigné.
    """

    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint("moyenne IS NULL OR (moyenne >= 0 AND moyenne <= 20)", name="moyenne"),
        CheckConstraint("budget_mensuel_fcfa IS NULL OR budget_mensuel_fcfa >= 0", name="budget"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    serie: Mapped[str | None] = mapped_column(String(10), default=None)
    annee_bac: Mapped[int | None] = mapped_column(Integer, default=None)
    moyenne: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), default=None)
    matieres_preferees: Mapped[list[str]] = mapped_column(JSON, default=list)
    centres_interet: Mapped[list[str]] = mapped_column(JSON, default=list)
    aisance_maths: Mapped[Aisance | None] = mapped_column(_enum(Aisance), default=None)
    aisance_expression: Mapped[Aisance | None] = mapped_column(_enum(Aisance), default=None)
    niveau_vise: Mapped[str | None] = mapped_column(String(20), default=None)
    filiere: Mapped[str | None] = mapped_column(String(120), default=None)
    type_formation: Mapped[str | None] = mapped_column(String(120), default=None)
    destination: Mapped[str | None] = mapped_column(String(80), default=None)
    pays_envisages: Mapped[list[str]] = mapped_column(JSON, default=list)
    budget_mensuel_fcfa: Mapped[int | None] = mapped_column(Integer, default=None)

    resultats: Mapped[list["SchoolResult"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="SchoolResult.matiere"
    )


class SchoolResult(Base):
    """Note obtenue dans une matière (bac ou dernière année)."""

    __tablename__ = "school_results"
    __table_args__ = (CheckConstraint("note >= 0 AND note <= 20", name="note"),)

    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True
    )
    matiere: Mapped[str] = mapped_column(String(60), primary_key=True)
    note: Mapped[Decimal] = mapped_column(Numeric(4, 2))


class ParentProfile(TimestampMixin, Base):
    __tablename__ = "parent_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    lien: Mapped[LienParental | None] = mapped_column(_enum(LienParental), default=None)
