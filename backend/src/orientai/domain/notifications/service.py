"""Cas d'usage des notifications.

- Les autres modules publient une notification avec `push` (dans leur transaction).
- Les rappels d'échéance des opportunités suivies sont créés à la consultation
  (`refresh_deadlines`) : pas de tâche planifiée nécessaire pour l'affichage in-app ;
  chaque rappel porte une clé unique, il n'est donc jamais créé deux fois.
"""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.core.errors import NotFoundError
from orientai.core.logging import get_logger
from orientai.domain.notifications.models import Notification, NotificationKind
from orientai.domain.notifications.repository import NotificationRepository
from orientai.domain.opportunities.models import ApplicationStatus, SavedOpportunity
from orientai.domain.opportunities.repository import OpportunityRepository

logger = get_logger(__name__)

# Rappels à J-30, J-7 et J-1 (le plus proche seulement si plusieurs sont franchis).
DEADLINE_THRESHOLDS = (1, 7, 30)
# Candidatures encore à faire : inutile de rappeler une échéance déjà traitée.
OPEN_STATUSES = frozenset({ApplicationStatus.INTERESSE, ApplicationStatus.EN_PREPARATION})
TITLE_MAX = 200  # longueur de la colonne title


def _when(days: int) -> str:
    if days == 0:
        return "aujourd'hui"
    if days == 1:
        return "demain"
    return f"dans {days} jours"


def deadline_reminder(saved: SavedOpportunity, today: date) -> Notification | None:
    """Rappel dû pour cette opportunité suivie, ou None."""
    opportunity = saved.opportunity
    key_date = opportunity.key_date
    if key_date is None or saved.status not in OPEN_STATUSES:
        return None
    days = (key_date - today).days
    threshold = next((t for t in DEADLINE_THRESHOLDS if 0 <= days <= t), None)
    if threshold is None:
        return None
    label = opportunity.key_date_label or "Date clé"
    title = f"{opportunity.title} : {label.lower()} {_when(days)}"
    return Notification(
        user_id=saved.user_id,
        kind=NotificationKind.ECHEANCE,
        title=title if len(title) <= TITLE_MAX else f"{title[: TITLE_MAX - 1]}…",
        body=f"{label} le {key_date:%d/%m/%Y}. Vérifie la date auprès de l'organisme.",
        link=f"/bourses/{opportunity.slug}",
        dedupe_key=f"echeance:{opportunity.slug}:{key_date.isoformat()}:j{threshold}",
    )


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = NotificationRepository(session)

    def push(
        self,
        user_id: uuid.UUID,
        kind: NotificationKind,
        title: str,
        *,
        body: str | None = None,
        link: str | None = None,
    ) -> None:
        """Ajoute une notification à la transaction en cours (validée par l'appelant)."""
        self._repo.add(Notification(user_id=user_id, kind=kind, title=title, body=body, link=link))

    async def refresh_deadlines(self, user_id: uuid.UUID, today: date | None = None) -> None:
        today = today or date.today()
        saved = await OpportunityRepository(self._session).saved_for(user_id)
        due = [n for s in saved if (n := deadline_reminder(s, today)) is not None]
        known = await self._repo.existing_keys(user_id, [n.dedupe_key for n in due if n.dedupe_key])
        fresh = [n for n in due if n.dedupe_key not in known]
        if not fresh:
            return
        for notification in fresh:
            self._repo.add(notification)
        try:
            await self._session.commit()
        except IntegrityError:
            # Deux consultations simultanées : l'autre a déjà créé ces rappels.
            await self._session.rollback()
            logger.info("notifications.deadline_race", user_id=str(user_id))

    async def list_for(self, user_id: uuid.UUID, limit: int = 50) -> list[Notification]:
        await self.refresh_deadlines(user_id)
        return await self._repo.list_for(user_id, limit)

    async def unread_count(self, user_id: uuid.UUID) -> int:
        await self.refresh_deadlines(user_id)
        return await self._repo.unread_count(user_id)

    async def mark_read(self, user_id: uuid.UUID, notification_id: uuid.UUID) -> Notification:
        notification = await self._repo.get(notification_id)
        if notification is None or notification.user_id != user_id:
            raise NotFoundError("Notification introuvable")
        if notification.read_at is None:
            notification.read_at = datetime.now(UTC)
            await self._session.commit()
        return notification

    async def mark_all_read(self, user_id: uuid.UUID) -> None:
        await self._repo.mark_all_read(user_id, datetime.now(UTC))
        await self._session.commit()
