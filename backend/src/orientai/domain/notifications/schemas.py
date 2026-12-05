"""Contrats d'API des notifications."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from orientai.domain.notifications.models import NotificationKind


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: NotificationKind
    title: str
    body: str | None
    link: str | None
    created_at: datetime
    read_at: datetime | None


class UnreadCount(BaseModel):
    unread: int
