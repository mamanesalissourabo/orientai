"""Comptes utilisateurs, rôles et sessions (jetons de rafraîchissement)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from orientai.db.base import Base, TimestampMixin, UTCDateTime


class Role(StrEnum):
    BACHELIER = "bachelier"
    PARENT = "parent"
    ADMIN = "admin"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)  # en minuscules
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Recevoir les notifications par e-mail (en plus de l'application).
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    role_links: Mapped[list["UserRole"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def roles(self) -> list[Role]:
        return sorted(link.role for link in self.role_links)

    def has_role(self, role: Role) -> bool:
        return role in self.roles


class UserRole(Base):
    """Un utilisateur peut cumuler plusieurs rôles (ex. parent et administrateur)."""

    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[Role] = mapped_column(
        Enum(Role, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e]),
        primary_key=True,
    )

    user: Mapped[User] = relationship(back_populates="role_links")


class RefreshToken(TimestampMixin, Base):
    """Session ouverte : seule l'empreinte du jeton est stockée.

    Rotation à chaque rafraîchissement ; la réutilisation d'un jeton déjà remplacé
    (signe de vol) révoque toutes les sessions de l'utilisateur.
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)

    user: Mapped[User] = relationship(lazy="joined")
