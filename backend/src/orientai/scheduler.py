"""Planificateur des tâches de fond (rappels d'échéance, e-mails).

Démarré dans le lifespan de l'application si `scheduler_enabled` : à n'activer que
sur un seul processus (sinon chaque worker enverrait les mêmes e-mails).
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.core.config import Settings
from orientai.core.mail import build_mailer
from orientai.domain.notifications.delivery import refresh_all_deadlines, send_email_digests


def build_scheduler(
    settings: Settings, sessions: async_sessionmaker[AsyncSession]
) -> AsyncIOScheduler:
    mailer = build_mailer(settings)
    scheduler = AsyncIOScheduler(timezone=settings.scheduler_timezone)
    # Tâches courtes, idempotentes : un passage manqué est simplement rattrapé au suivant.
    common = {"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600}
    scheduler.add_job(
        refresh_all_deadlines,
        CronTrigger(hour=settings.reminders_hour, timezone=settings.scheduler_timezone),
        args=[sessions],
        id="reminders",
        **common,
    )
    scheduler.add_job(
        send_email_digests,
        IntervalTrigger(minutes=settings.email_digest_minutes),
        args=[sessions, mailer, settings],
        id="emails",
        **common,
    )
    return scheduler
