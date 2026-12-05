"""Cas d'usage de la relation parent-bachelier.

Règles :
- le parent demande l'accès avec l'e-mail du bachelier ; ni la réponse ni la liste de ses
  demandes ne révèlent si un compte bachelier existe (la demande est enregistrée dans
  tous les cas et reste en attente si personne ne peut y répondre) ;
- seul le bachelier accepte ou refuse ; il peut révoquer un accès à tout moment ;
  le parent peut retirer sa demande ou renoncer à l'accès ;
- le parent ne lit le profil que si la relation est acceptée ; sinon 404 (et non 403),
  pour ne pas confirmer l'existence du compte ;
- après un refus ou une révocation, une nouvelle demande rouvre la même relation.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from orientai.core.errors import ConflictError, NotFoundError
from orientai.core.logging import get_logger
from orientai.domain.family.models import ACTIVE_STATUSES, LinkStatus, ParentStudentLink
from orientai.domain.family.repository import FamilyRepository
from orientai.domain.family.schemas import LinkForParent, LinkForStudent
from orientai.domain.notifications import NotificationKind, NotificationService
from orientai.domain.users.models import Role, User
from orientai.domain.users.repository import UserRepository

logger = get_logger(__name__)

MAX_PENDING_REQUESTS = 10  # limite le démarchage abusif
LINK_NOT_FOUND = "Relation introuvable"


def for_parent(link: ParentStudentLink) -> LinkForParent:
    accepted = link.status == LinkStatus.ACCEPTEE
    return LinkForParent(
        id=link.id,
        status=link.status,
        requested_email=link.requested_email,
        student_id=link.student_id if accepted else None,
        student_name=link.student.full_name if accepted and link.student else None,
        requested_at=link.requested_at,
        responded_at=link.responded_at,
        revoked_at=link.revoked_at,
    )


def for_student(link: ParentStudentLink) -> LinkForStudent:
    return LinkForStudent(
        id=link.id,
        status=link.status,
        parent_name=link.parent.full_name,
        parent_email=link.parent.email,
        requested_at=link.requested_at,
        responded_at=link.responded_at,
        revoked_at=link.revoked_at,
    )


class FamilyService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._links = FamilyRepository(session)
        self._users = UserRepository(session)
        self._notifications = NotificationService(session)

    # --- Côté parent ---------------------------------------------------------

    async def request_access(self, parent: User, student_email: str) -> None:
        """Crée ou rouvre une demande, que l'e-mail corresponde ou non à un bachelier."""
        link = await self._links.get_request(parent.id, student_email)
        # Plafond appliqué aux nouvelles demandes ; renvoyer une demande active est sans effet.
        reopening = link is None or link.status not in ACTIVE_STATUSES
        if reopening and await self._links.count_pending_from(parent.id) >= MAX_PENDING_REQUESTS:
            raise ConflictError("Trop de demandes en attente : patientez ou retirez-en une")
        student = await self._users.get_by_email(student_email)
        if (
            student is None
            or student.id == parent.id
            or not student.is_active
            or not student.has_role(Role.BACHELIER)
        ):
            # Enregistrée quand même, sans destinataire : rien ne la distingue côté parent.
            logger.info("family.request_without_student")
            student = None
        now = datetime.now(UTC)
        if student is not None and reopening:
            self._notify_student_of_request(parent, student)
        if link is None:
            self._links.add(
                ParentStudentLink(
                    parent_id=parent.id,
                    student_id=student.id if student else None,
                    requested_email=student_email,
                    requested_at=now,
                )
            )
        elif link.status not in ACTIVE_STATUSES:
            link.status = LinkStatus.EN_ATTENTE
            link.student_id = student.id if student else None
            link.requested_at = now
            link.responded_at = None
            link.revoked_at = None
        # Demande déjà en attente ou acceptée : rien à faire (idempotent).
        await self._session.commit()

    async def links_of_parent(self, parent: User) -> list[ParentStudentLink]:
        return await self._links.list_for_parent(parent.id)

    async def withdraw(self, parent: User, link_id: uuid.UUID) -> ParentStudentLink:
        """Le parent retire sa demande ou renonce à l'accès."""
        link = await self._get_owned(link_id, parent_id=parent.id)
        if link.status not in ACTIVE_STATUSES:
            raise ConflictError("Cette relation n'est plus active")
        self._close(link, LinkStatus.REVOQUEE)
        await self._session.commit()
        return link

    async def accessible_student(self, parent: User, student_id: uuid.UUID) -> User:
        """Bachelier dont le parent peut consulter le profil (relation acceptée)."""
        link = await self._links.get_pair(parent.id, student_id)
        if (
            link is None
            or link.status != LinkStatus.ACCEPTEE
            or link.student is None
            or not link.student.is_active
        ):
            raise NotFoundError("Profil introuvable")
        logger.info("family.parent_access", parent_id=str(parent.id), student_id=str(student_id))
        return link.student

    # --- Côté bachelier ------------------------------------------------------

    async def links_of_student(self, student: User) -> list[ParentStudentLink]:
        await self._links.attach_orphans(student.id, student.email)
        await self._session.commit()
        return await self._links.list_for_student(student.id)

    async def respond(
        self, student: User, link_id: uuid.UUID, *, accept: bool
    ) -> ParentStudentLink:
        link = await self._get_owned(link_id, student_id=student.id)
        if link.status != LinkStatus.EN_ATTENTE:
            raise ConflictError("Cette demande a déjà été traitée")
        link.status = LinkStatus.ACCEPTEE if accept else LinkStatus.REFUSEE
        link.responded_at = datetime.now(UTC)
        if accept:
            self._notifications.push(
                link.parent_id,
                NotificationKind.ACCES_ACCEPTE,
                f"{student.full_name} vous a donné accès à son profil",
                link=f"/famille/{student.id}",
            )
        else:
            self._notifications.push(
                link.parent_id,
                NotificationKind.ACCES_REFUSE,
                f"Votre demande d'accès ({link.requested_email}) a été refusée",
                link="/famille",
            )
        await self._session.commit()
        logger.info("family.request_answered", link_id=str(link.id), accepted=accept)
        return link

    async def revoke(self, student: User, link_id: uuid.UUID) -> ParentStudentLink:
        link = await self._get_owned(link_id, student_id=student.id)
        if link.status != LinkStatus.ACCEPTEE:
            raise ConflictError("Seul un accès accepté peut être révoqué")
        self._close(link, LinkStatus.REVOQUEE)
        self._notifications.push(
            link.parent_id,
            NotificationKind.ACCES_RETIRE,
            f"{student.full_name} a retiré votre accès à son profil",
            link="/famille",
        )
        await self._session.commit()
        logger.info("family.access_revoked", link_id=str(link.id))
        return link

    # --- Interne -------------------------------------------------------------

    def _notify_student_of_request(self, parent: User, student: User) -> None:
        self._notifications.push(
            student.id,
            NotificationKind.DEMANDE_ACCES,
            f"{parent.full_name} demande à suivre ton orientation",
            body="Accepte ou refuse depuis l'espace « Accès parents ».",
            link="/famille",
        )

    async def _get_owned(
        self,
        link_id: uuid.UUID,
        *,
        parent_id: uuid.UUID | None = None,
        student_id: uuid.UUID | None = None,
    ) -> ParentStudentLink:
        """Relation appartenant à l'utilisateur, sinon 404 (jamais 403)."""
        link = await self._links.get(link_id)
        if (
            link is None
            or (parent_id is not None and link.parent_id != parent_id)
            or (student_id is not None and link.student_id != student_id)
        ):
            raise NotFoundError(LINK_NOT_FOUND)
        return link

    @staticmethod
    def _close(link: ParentStudentLink, status: LinkStatus) -> None:
        link.status = status
        link.revoked_at = datetime.now(UTC)
