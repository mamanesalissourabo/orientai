"""Notifications in-app : un message court, un lien vers l'écran concerné, lu ou non."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum, ForeignKey, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from orientai.db.base import Base, UTCDateTime, utcnow


class NotificationKind(StrEnum):
    DEMANDE_ACCES = "demande_acces"  # un parent demande l'accès (au bachelier)
    ACCES_ACCEPTE = "acces_accepte"  # réponses du bachelier (au parent)
    ACCES_REFUSE = "acces_refuse"
    ACCES_RETIRE = "acces_retire"
    ECHEANCE = "echeance"  # date clé proche d'une opportunité suivie


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        # Un rappel donné n'est créé qu'une fois (voir dedupe_key).
        UniqueConstraint("user_id", "dedupe_key", name="notification_dedupe"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[NotificationKind] = mapped_column(
        Enum(
            NotificationKind,
            native_enum=False,
            length=30,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str | None] = mapped_column(String(500), default=None)
    link: Mapped[str | None] = mapped_column(String(200), default=None)  # chemin du front
    dedupe_key: Mapped[str | None] = mapped_column(String(200), default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    # Traitée par l'envoi d'e-mails (envoyée, ou écartée : déjà lue, e-mails désactivés…).
    emailed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
