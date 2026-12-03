"""Conversations avec l'assistant et leurs messages."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from orientai.db.base import Base, TimestampMixin, UTCDateTime, utcnow


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class Conversation(TimestampMixin, Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    # État du parcours d'orientation (ai.funnel.FunnelState sérialisé).
    funnel: Mapped[dict[str, Any]] = mapped_column(JSON)
    message_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.position",
        # Les messages se lisent via le repository (pagination) : tout chargement
        # implicite est une erreur ; la base supprime les messages en cascade.
        lazy="raise",
        passive_deletes=True,
    )


class Message(Base):
    __tablename__ = "messages"
    # Ordre garanti par une position explicite, et non par l'horodatage (deux messages
    # enregistrés à quelques millisecondes d'écart peuvent avoir la même date).
    __table_args__ = (UniqueConstraint("conversation_id", "position", name="position"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    role: Mapped[MessageRole] = mapped_column(
        Enum(
            MessageRole,
            native_enum=False,
            length=10,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    content: Mapped[str] = mapped_column(Text)
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    funnel_step: Mapped[str | None] = mapped_column(String(30), default=None)
    intent: Mapped[str | None] = mapped_column(String(30), default=None)
    # Rapport de vérification de la réponse (chiffres, établissements, citations).
    verification: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")
