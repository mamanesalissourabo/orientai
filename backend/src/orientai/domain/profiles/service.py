"""Cas d'usage des profils : lecture, mise à jour partielle, notes, pont vers l'agent."""

import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from orientai.ai.funnel import StudentProfile as FunnelProfile
from orientai.domain.profiles.models import ParentProfile, SchoolResult, StudentProfile
from orientai.domain.profiles.repository import ProfileRepository
from orientai.domain.profiles.schemas import (
    ParentProfileUpdate,
    SchoolResultIn,
    StudentProfileRead,
    StudentProfileUpdate,
)

# Informations qui conditionnent la qualité des conseils (indicateur de complétude).
KEY_FIELDS = (
    "serie",
    "moyenne",
    "matieres_preferees",
    "centres_interet",
    "aisance_maths",
    "aisance_expression",
    "niveau_vise",
    "budget_mensuel_fcfa",
)
LIST_FIELDS = frozenset({"matieres_preferees", "centres_interet", "pays_envisages"})


def completion(profile: StudentProfile) -> int:
    filled = sum(1 for name in KEY_FIELDS if getattr(profile, name) not in (None, []))
    return round(100 * filled / len(KEY_FIELDS))


def _format_decimal(value: Decimal) -> str:
    return f"{value.normalize():f}".replace(".", ",")


def to_funnel_profile(profile: StudentProfile) -> FunnelProfile:
    """Profil enregistré -> profil de l'entonnoir, point de départ de la conversation."""
    return FunnelProfile(
        serie=profile.serie,
        moyenne=f"{_format_decimal(profile.moyenne)}/20" if profile.moyenne is not None else None,
        matieres_preferees=list(profile.matieres_preferees),
        aisance_maths=profile.aisance_maths.value if profile.aisance_maths else None,
        aisance_expression=profile.aisance_expression.value if profile.aisance_expression else None,
        niveau_vise=profile.niveau_vise,
        filiere=profile.filiere,
        type_formation=profile.type_formation,
        destination=profile.destination,
        budget=(
            f"{profile.budget_mensuel_fcfa:,} FCFA par mois".replace(",", " ")
            if profile.budget_mensuel_fcfa is not None
            else None
        ),
    )


def to_read(profile: StudentProfile) -> StudentProfileRead:
    fields = {
        name: getattr(profile, name)
        for name in StudentProfileRead.model_fields
        if name != "completion"
    }
    fields["completion"] = completion(profile)
    return StudentProfileRead.model_validate(fields, from_attributes=True)


class ProfileService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._profiles = ProfileRepository(session)

    async def get_student(self, user_id: uuid.UUID) -> StudentProfile:
        """Profil du bachelier, créé vide au premier accès."""
        profile = await self._profiles.get_student(user_id)
        if profile is None:
            profile = StudentProfile(
                user_id=user_id,
                matieres_preferees=[],
                centres_interet=[],
                pays_envisages=[],
                resultats=[],
            )
            self._profiles.add(profile)
            await self._session.commit()
        return profile

    async def update_student(
        self, user_id: uuid.UUID, data: StudentProfileUpdate
    ) -> StudentProfile:
        profile = await self.get_student(user_id)
        # Seuls les champs envoyés sont modifiés ; null efface (listes : remises à vide).
        for name in data.model_fields_set:
            value = getattr(data, name)
            if value is None and name in (
                "matieres_preferees",
                "centres_interet",
                "pays_envisages",
            ):
                value = []
            setattr(profile, name, value)
        await self._session.commit()
        return profile

    async def replace_results(
        self, user_id: uuid.UUID, results: list[SchoolResultIn]
    ) -> StudentProfile:
        """Remplace l'ensemble des notes (une par matière, la dernière l'emporte)."""
        profile = await self.get_student(user_id)
        by_subject = {r.matiere.strip(): r.note for r in results}
        profile.resultats.clear()
        await self._session.flush()
        profile.resultats.extend(
            SchoolResult(matiere=matiere, note=note) for matiere, note in by_subject.items()
        )
        await self._session.commit()
        await self._session.refresh(profile, ["resultats"])
        return profile

    async def get_parent(self, user_id: uuid.UUID) -> ParentProfile:
        profile = await self._profiles.get_parent(user_id)
        if profile is None:
            profile = ParentProfile(user_id=user_id)
            self._profiles.add(profile)
            await self._session.commit()
        return profile

    async def update_parent(self, user_id: uuid.UUID, data: ParentProfileUpdate) -> ParentProfile:
        profile = await self.get_parent(user_id)
        for name in data.model_fields_set:
            setattr(profile, name, getattr(data, name))
        await self._session.commit()
        return profile
