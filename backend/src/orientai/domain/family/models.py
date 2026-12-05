"""Relation parent-bachelier : le parent demande, le bachelier décide."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from orientai.db.base import Base, TimestampMixin, UTCDateTime, utcnow
from orientai.domain.users.models import User


class LinkStatus(StrEnum):
    EN_ATTENTE = "en_attente"
    ACCEPTEE = "acceptee"
    REFUSEE = "refusee"
    REVOQUEE = "revoquee"


ACTIVE_STATUSES = frozenset({LinkStatus.EN_ATTENTE, LinkStatus.ACCEPTEE})


class ParentStudentLink(TimestampMixin, Base):
    """Une demande par couple parent / e-mail demandé ; une nouvelle demande la rouvre.

    La demande est enregistrée même si aucun compte bachelier ne correspond à l'e-mail
    (`student_id` vide) : le parent voit alors exactement la même chose que pour un compte
    existant, ce qui empêche de tester l'existence d'un compte. Si le bachelier s'inscrit
    ensuite avec cet e-mail, la demande lui est rattachée.
    """

    __tablename__ = "parent_student_links"
    __table_args__ = (
        UniqueConstraint("parent_id", "student_id", name="parent_student"),
        UniqueConstraint("parent_id", "requested_email", name="parent_requested_email"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    parent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, default=None
    )
    # E-mail saisi par le parent (normalisé), affiché dans sa liste de demandes.
    requested_email: Mapped[str] = mapped_column(String(254))
    status: Mapped[LinkStatus] = mapped_column(
        Enum(
            LinkStatus,
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=LinkStatus.EN_ATTENTE,
    )
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    responded_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)

    parent: Mapped[User] = relationship(foreign_keys=[parent_id], lazy="joined")
    student: Mapped[User | None] = relationship(foreign_keys=[student_id], lazy="joined")
