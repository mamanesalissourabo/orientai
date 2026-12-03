"""Contrats d'API des conversations."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from orientai.domain.conversations.models import MessageRole

MAX_MESSAGE_LENGTH = 2000


class ConversationCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    funnel_step: str = Field(description="Étape actuelle du parcours d'orientation")
    created_at: datetime
    updated_at: datetime


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: MessageRole
    content: str
    sources: list[dict[str, Any]]
    funnel_step: str | None
    verification: dict[str, Any] | None
    created_at: datetime


class ConversationDetail(ConversationRead):
    messages: list[MessageRead]


class MessageCreate(BaseModel):
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_LENGTH)
    ]


class ErrorEvent(BaseModel):
    """Erreur survenue pendant la génération (l'en-tête HTTP 200 est déjà parti)."""

    type: Literal["error"] = "error"
    code: str
    message: str


class SavedEvent(BaseModel):
    """La réponse a été enregistrée : identifiant du message assistant."""

    type: Literal["saved"] = "saved"
    message_id: uuid.UUID
