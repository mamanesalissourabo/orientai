"""Contrats d'API du module utilisateurs."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from orientai.domain.users.models import Role


def _normalize_email(value: str) -> str:
    return value.strip().lower()


Email = Annotated[EmailStr, AfterValidator(_normalize_email)]
# Bornes : 8 caractères minimum (NIST 800-63B), 128 maximum (coût du hachage borné).
Password = Annotated[str, Field(min_length=8, max_length=128)]


class RegisterRequest(BaseModel):
    email: Email
    password: Password
    full_name: Annotated[str, Field(min_length=2, max_length=120)]
    # Le rôle administrateur ne s'obtient jamais par inscription publique.
    role: Literal[Role.BACHELIER, Role.PARENT] = Role.BACHELIER


class LoginRequest(BaseModel):
    email: Email
    password: Annotated[str, Field(min_length=1, max_length=128)]


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int  # secondes


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    roles: list[Role]
    email_notifications: bool
    created_at: datetime


class PreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email_notifications: bool | None = None
