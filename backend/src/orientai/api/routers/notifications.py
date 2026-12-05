"""Notifications de l'utilisateur connecté."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from orientai.api.dependencies import CurrentUserDep, NotificationServiceDep
from orientai.domain.notifications.schemas import NotificationRead, UnreadCount

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(
    user: CurrentUserDep,
    notifications: NotificationServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[NotificationRead]:
    items = await notifications.list_for(user.id, limit)
    return [NotificationRead.model_validate(n) for n in items]


@router.get("/unread-count")
async def unread_count(user: CurrentUserDep, notifications: NotificationServiceDep) -> UnreadCount:
    return UnreadCount(unread=await notifications.unread_count(user.id))


@router.post("/{notification_id}/read")
async def mark_read(
    notification_id: uuid.UUID, user: CurrentUserDep, notifications: NotificationServiceDep
) -> NotificationRead:
    return NotificationRead.model_validate(await notifications.mark_read(user.id, notification_id))


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
async def mark_all_read(user: CurrentUserDep, notifications: NotificationServiceDep) -> None:
    await notifications.mark_all_read(user.id)
