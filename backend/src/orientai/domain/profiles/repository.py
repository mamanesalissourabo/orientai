"""Accès aux profils."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from orientai.domain.profiles.models import ParentProfile, StudentProfile


class ProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_student(self, user_id: uuid.UUID) -> StudentProfile | None:
        return await self._session.get(StudentProfile, user_id)

    async def get_parent(self, user_id: uuid.UUID) -> ParentProfile | None:
        return await self._session.get(ParentProfile, user_id)

    def add(self, profile: StudentProfile | ParentProfile) -> None:
        self._session.add(profile)
