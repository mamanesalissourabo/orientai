"""Tâches de fond des notifications : rappels pour tous, envoi groupé par e-mail.

Exécutées par le planificateur (`orientai.scheduler`) ou à la main
(`orientai jobs reminders|emails`).
"""

import html
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.core.config import Settings
from orientai.core.logging import get_logger
from orientai.core.mail import Mail, Mailer
from orientai.domain.notifications.models import Notification
from orientai.domain.notifications.service import OPEN_STATUSES, NotificationService
from orientai.domain.opportunities.models import SavedOpportunity
from orientai.domain.users.models import User

logger = get_logger(__name__)

# Notifications plus anciennes ignorées : pas de rafale d'e-mails après une interruption.
MAX_EMAIL_AGE = timedelta(days=2)


async def refresh_all_deadlines(sessions: async_sessionmaker[AsyncSession]) -> int:
    """Crée les rappels d'échéance de tous les bacheliers ; renvoie le nombre de comptes vus."""
    async with sessions() as session:
        user_ids = list(
            await session.scalars(
                select(SavedOpportunity.user_id)
                .where(SavedOpportunity.status.in_(OPEN_STATUSES))
                .distinct()
            )
        )
    for user_id in user_ids:
        # Une session par compte : une erreur isolée n'interrompt pas les autres.
        async with sessions() as session:
            await NotificationService(session).refresh_deadlines(user_id)
    logger.info("jobs.reminders", users=len(user_ids))
    return len(user_ids)


@dataclass(frozen=True)
class DigestReport:
    sent: int
    skipped: int


def _link(settings: Settings, path: str | None) -> str:
    return f"{settings.app_base_url.rstrip('/')}{path or '/notifications'}"


def build_digest(user: User, items: list[Notification], settings: Settings) -> Mail:
    """Un e-mail par compte, listant ses nouvelles notifications."""
    first = items[0]
    subject = first.title if len(items) == 1 else f"{len(items)} nouvelles notifications OrientAI"
    lines = [f"Bonjour {user.full_name},", ""]
    for n in items:
        lines.append(f"- {n.title}")
        if n.body:
            lines.append(f"  {n.body}")
        lines.append(f"  {_link(settings, n.link)}")
    lines += [
        "",
        "Pour ne plus recevoir ces e-mails : Mon profil > Notifications par e-mail.",
        "— OrientAI",
    ]
    rows = "".join(
        f'<li style="margin-bottom:12px"><a href="{html.escape(_link(settings, n.link))}">'
        f"{html.escape(n.title)}</a>"
        + (f'<br><span style="color:#555">{html.escape(n.body)}</span>' if n.body else "")
        + "</li>"
        for n in items
    )
    body = (
        f"<p>Bonjour {html.escape(user.full_name)},</p><ul>{rows}</ul>"
        '<p style="color:#777;font-size:12px">Pour ne plus recevoir ces e-mails : '
        "Mon profil &gt; Notifications par e-mail.</p>"
    )
    return Mail(to=user.email, subject=subject, text="\n".join(lines), html=body)


async def send_email_digests(
    sessions: async_sessionmaker[AsyncSession],
    mailer: Mailer,
    settings: Settings,
    now: datetime | None = None,
) -> DigestReport:
    """Envoie les notifications non lues qui n'ont pas encore été traitées.

    Sont écartées (et marquées traitées, pour ne pas s'accumuler) : celles déjà lues
    dans l'application, trop anciennes, ou destinées à un compte sans e-mails.
    """
    now = now or datetime.now(UTC)
    ripe = now - timedelta(minutes=settings.email_min_age_minutes)
    async with sessions() as session:
        pending = list(
            await session.scalars(
                select(Notification)
                .where(Notification.emailed_at.is_(None), Notification.created_at <= ripe)
                .order_by(Notification.created_at)
            )
        )
        by_user: dict[uuid.UUID, list[Notification]] = defaultdict(list)
        skipped: list[Notification] = []
        for n in pending:
            if n.read_at is not None or n.created_at < now - MAX_EMAIL_AGE:
                skipped.append(n)
            else:
                by_user[n.user_id].append(n)
        users = (
            {u.id: u for u in await session.scalars(select(User).where(User.id.in_(list(by_user))))}
            if by_user
            else {}
        )

        sent = 0
        for user_id, items in by_user.items():
            user = users.get(user_id)
            if user is None or not user.is_active or not user.email_notifications:
                skipped.extend(items)
                continue
            try:
                await mailer.send(build_digest(user, items, settings))
            except Exception:  # serveur SMTP indisponible : nouvel essai au prochain passage
                logger.exception("mail.failed", user_id=str(user_id))
                continue
            sent += 1
            await _mark(session, items, now)
        await _mark(session, skipped, now)
    logger.info("jobs.emails", sent=sent, skipped=len(skipped))
    return DigestReport(sent=sent, skipped=len(skipped))


async def _mark(session: AsyncSession, items: list[Notification], now: datetime) -> None:
    if not items:
        return
    await session.execute(
        update(Notification)
        .where(Notification.id.in_([n.id for n in items]))
        .values(emailed_at=now)
    )
    await session.commit()
