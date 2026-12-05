"""Envoi des notifications par e-mail et rappels pour tous les comptes."""

from datetime import UTC, date, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.core.config import Settings
from orientai.core.mail import Mail
from orientai.domain.notifications import Notification, NotificationKind
from orientai.domain.notifications.delivery import (
    build_digest,
    refresh_all_deadlines,
    send_email_digests,
)
from orientai.domain.opportunities import Opportunity, OpportunityService, SavedOpportunity
from orientai.domain.opportunities.schemas import OpportunityDataset
from orientai.domain.users.models import User

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
SETTINGS = Settings(
    app_env="test", agent_enabled=False, scheduler_enabled=False, app_base_url="https://app.test"
)


class FakeMailer:
    def __init__(self, fail_for: set[str] | None = None) -> None:
        self.sent: list[Mail] = []
        self.fail_for = fail_for or set()

    async def send(self, mail: Mail) -> None:
        if mail.to in self.fail_for:
            raise ConnectionError("SMTP indisponible")
        self.sent.append(mail)


def _user(email: str, *, emails: bool = True) -> User:
    return User(
        email=email, password_hash="x", full_name=email.split("@")[0], email_notifications=emails
    )


def _notif(
    user: User, title: str, *, age: timedelta = timedelta(hours=1), read: bool = False
) -> Notification:
    return Notification(
        user_id=user.id,
        kind=NotificationKind.ECHEANCE,
        title=title,
        link="/bourses/x",
        created_at=NOW - age,
        read_at=NOW if read else None,
    )


async def _store(sessions: async_sessionmaker[AsyncSession], *items: object) -> None:
    async with sessions() as session:
        for item in items:
            session.add(item)
            await session.flush()
        await session.commit()


async def _pending(sessions: async_sessionmaker[AsyncSession]) -> list[str]:
    async with sessions() as session:
        result = await session.scalars(
            select(Notification.title).where(Notification.emailed_at.is_(None))
        )
        return sorted(result)


async def test_one_digest_per_user_and_filtered_notifications(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    aicha, moussa, silent = (
        _user("aicha@example.com"),
        _user("moussa@example.com"),
        _user("silent@example.com", emails=False),
    )
    await _store(session_factory, aicha, moussa, silent)
    await _store(
        session_factory,
        _notif(aicha, "A1"),
        _notif(aicha, "A2"),
        _notif(aicha, "A lue", read=True),
        _notif(aicha, "A trop vieille", age=timedelta(days=3)),
        _notif(aicha, "A trop récente", age=timedelta(minutes=2)),
        _notif(moussa, "M1"),
        _notif(silent, "S1"),
    )
    mailer = FakeMailer()

    report = await send_email_digests(session_factory, mailer, SETTINGS, now=NOW)

    assert report.sent == 2 and report.skipped == 3  # lue, trop vieille, e-mails désactivés
    by_recipient = {m.to: m for m in mailer.sent}
    assert by_recipient["aicha@example.com"].subject == "2 nouvelles notifications OrientAI"
    assert by_recipient["moussa@example.com"].subject == "M1"
    # La plus récente attend le prochain passage (le temps d'être lue dans l'application).
    assert await _pending(session_factory) == ["A trop récente"]

    # Deuxième passage : rien n'est renvoyé.
    again = FakeMailer()
    await send_email_digests(session_factory, again, SETTINGS, now=NOW)
    assert again.sent == []


async def test_failed_send_is_retried_next_time(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    aicha = _user("aicha@example.com")
    await _store(session_factory, aicha)
    await _store(session_factory, _notif(aicha, "A1"))

    report = await send_email_digests(
        session_factory, FakeMailer(fail_for={"aicha@example.com"}), SETTINGS, now=NOW
    )
    assert report.sent == 0
    assert await _pending(session_factory) == ["A1"]

    mailer = FakeMailer()
    await send_email_digests(session_factory, mailer, SETTINGS, now=NOW)
    assert [m.subject for m in mailer.sent] == ["A1"]


def test_digest_content_links_and_escaping() -> None:
    user = _user("aicha@example.com")
    user.full_name = "Aïcha <b>"
    mail = build_digest(user, [_notif(user, "Bourse <X> demain")], SETTINGS)
    assert "https://app.test/bourses/x" in mail.text
    assert mail.html is not None
    assert "Bourse &lt;X&gt; demain" in mail.html and "Aïcha &lt;b&gt;" in mail.html


async def test_refresh_all_deadlines(session_factory: async_sessionmaker[AsyncSession]) -> None:
    today = date.today()
    dataset = {
        "sources": [{"key": "src", "title": "Source", "consulted_on": today}],
        "opportunities": [
            {
                "slug": "bourse-proche",
                "kind": "bourse",
                "title": "Bourse proche",
                "provider": "Agence",
                "key_date": today + timedelta(days=3),
                "source": "src",
                "verified_on": today,
            }
        ],
    }
    aicha = _user("aicha@example.com")
    await _store(session_factory, aicha)
    async with session_factory() as session:
        await OpportunityService(session).import_dataset(OpportunityDataset.model_validate(dataset))
        opportunity_id = await session.scalar(select(Opportunity.id))
        session.add(SavedOpportunity(user_id=aicha.id, opportunity_id=opportunity_id))
        await session.commit()

    assert await refresh_all_deadlines(session_factory) == 1
    await refresh_all_deadlines(session_factory)  # idempotent
    async with session_factory() as session:
        titles = list(await session.scalars(select(Notification.title)))
    assert titles == ["Bourse proche : date clé dans 3 jours"]


async def test_email_preference(client: AsyncClient) -> None:
    account = {"email": "eleve@example.com", "password": "motdepasse-solide", "full_name": "Élève"}
    await client.post("/api/v1/auth/register", json=account)
    token = (
        await client.post("/api/v1/auth/login", json={k: account[k] for k in ("email", "password")})
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert (await client.get("/api/v1/users/me", headers=headers)).json()["email_notifications"]
    response = await client.patch(
        "/api/v1/users/me/preferences", headers=headers, json={"email_notifications": False}
    )
    assert response.status_code == 200 and response.json()["email_notifications"] is False
    assert not (await client.get("/api/v1/users/me", headers=headers)).json()["email_notifications"]
