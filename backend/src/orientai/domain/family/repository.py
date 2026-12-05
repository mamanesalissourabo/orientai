"""Accès aux relations parent-bachelier."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.domain.family.models import LinkStatus, ParentStudentLink


class FamilyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, link_id: uuid.UUID) -> ParentStudentLink | None:
        return await self._session.get(ParentStudentLink, link_id)

    async def get_pair(
        self, parent_id: uuid.UUID, student_id: uuid.UUID
    ) -> ParentStudentLink | None:
        return await self._session.scalar(
            select(ParentStudentLink).where(
                ParentStudentLink.parent_id == parent_id,
                ParentStudentLink.student_id == student_id,
            )
        )

    async def get_request(self, parent_id: uuid.UUID, email: str) -> ParentStudentLink | None:
        return await self._session.scalar(
            select(ParentStudentLink).where(
                ParentStudentLink.parent_id == parent_id,
                ParentStudentLink.requested_email == email,
            )
        )

    async def attach_orphans(self, student_id: uuid.UUID, email: str) -> None:
        """Rattache au bachelier les demandes faites à son e-mail avant son inscription."""
        await self._session.execute(
            update(ParentStudentLink)
            .where(
                ParentStudentLink.student_id.is_(None),
                ParentStudentLink.requested_email == email,
            )
            .values(student_id=student_id)
        )

    async def list_for_parent(self, parent_id: uuid.UUID) -> list[ParentStudentLink]:
        result = await self._session.scalars(
            select(ParentStudentLink)
            .where(ParentStudentLink.parent_id == parent_id)
            .order_by(ParentStudentLink.requested_at.desc())
        )
        return list(result)

    async def list_for_student(self, student_id: uuid.UUID) -> list[ParentStudentLink]:
        result = await self._session.scalars(
            select(ParentStudentLink)
            .where(ParentStudentLink.student_id == student_id)
            .order_by(ParentStudentLink.requested_at.desc())
        )
        return list(result)

    async def count_pending_from(self, parent_id: uuid.UUID) -> int:
        return (
            await self._session.scalar(
                select(func.count()).where(
                    ParentStudentLink.parent_id == parent_id,
                    ParentStudentLink.status == LinkStatus.EN_ATTENTE,
                )
            )
            or 0
        )

    def add(self, link: ParentStudentLink) -> None:
        self._session.add(link)
