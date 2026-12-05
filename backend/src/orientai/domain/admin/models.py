"""Journal des opérations de maintenance (imports des YAML, ingestion de la base)."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from orientai.db.base import Base, UTCDateTime, utcnow


def _enum(enum_cls: type[StrEnum]) -> Enum:
    return Enum(
        enum_cls, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e]
    )


class RunKind(StrEnum):
    CATALOGUE = "catalogue"
    OPPORTUNITES = "opportunites"
    INGESTION = "ingestion"


class RunStatus(StrEnum):
    EN_COURS = "en_cours"
    REUSSI = "reussi"
    ECHEC = "echec"


class MaintenanceRun(Base):
    __tablename__ = "maintenance_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[RunKind] = mapped_column(_enum(RunKind), index=True)
    status: Mapped[RunStatus] = mapped_column(_enum(RunStatus), default=RunStatus.EN_COURS)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    # Empreinte des fichiers traités : « modifiés depuis » = empreinte actuelle différente.
    files_hash: Mapped[str | None] = mapped_column(String(64), default=None)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    # Vide : lancé en ligne de commande.
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
