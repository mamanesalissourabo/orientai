"""Contrats d'API de la relation parent-bachelier."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from orientai.domain.family.models import LinkStatus
from orientai.domain.users.schemas import Email


class AccessRequest(BaseModel):
    student_email: Email


class AccessRequestAck(BaseModel):
    """Réponse identique que le compte existe ou non (pas d'énumération des élèves)."""

    message: str = (
        "Si un compte bachelier correspond à cet e-mail, il a reçu votre demande. "
        "Vous aurez accès à son profil dès qu'il l'aura acceptée."
    )


class LinkForParent(BaseModel):
    """Vue du parent : le nom de l'élève n'apparaît qu'une fois l'accès accepté."""

    id: uuid.UUID
    status: LinkStatus
    requested_email: str = Field(description="E-mail saisi lors de la demande")
    student_id: uuid.UUID | None
    student_name: str | None
    requested_at: datetime
    responded_at: datetime | None
    revoked_at: datetime | None


class LinkForStudent(BaseModel):
    """Vue du bachelier : il voit qui demande l'accès pour décider en connaissance de cause."""

    id: uuid.UUID
    status: LinkStatus
    parent_name: str
    parent_email: str
    requested_at: datetime
    responded_at: datetime | None
    revoked_at: datetime | None
