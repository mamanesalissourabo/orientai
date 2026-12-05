"""Accès aux notifications."""

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.domain.notifications.models import Notification


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, notification: Notification) -> None:
        self._session.add(notification)

    async def get(self, notification_id: uuid.UUID) -> Notification | None:
        return await self._session.get(Notification, notification_id)

    async def list_for(self, user_id: uuid.UUID, limit: int) -> list[Notification]:
        result = await self._session.scalars(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
        return list(result)

    async def unread_count(self, user_id: uuid.UUID) -> int:
        count = await self._session.scalar(
            select(func.count()).where(
                Notification.user_id == user_id, Notification.read_at.is_(None)
            )
        )
        return count or 0

    async def existing_keys(self, user_id: uuid.UUID, keys: list[str]) -> set[str]:
        if not keys:
            return set()
        result = await self._session.scalars(
            select(Notification.dedupe_key).where(
                Notification.user_id == user_id, Notification.dedupe_key.in_(keys)
            )
        )
        return {key for key in result if key}

    async def mark_all_read(self, user_id: uuid.UUID, now: datetime) -> None:
        await self._session.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.read_at.is_(None))
            .values(read_at=now)
        )
