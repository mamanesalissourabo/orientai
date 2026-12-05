"""Notifications : rappels d'échéance, événements de la famille, lecture."""

import uuid
from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.domain.notifications import deadline_reminder
from orientai.domain.opportunities import (
    ApplicationStatus,
    Opportunity,
    OpportunityService,
    SavedOpportunity,
)
from orientai.domain.opportunities.schemas import OpportunityDataset

TODAY = date(2026, 12, 5)


def _saved(
    days: int | None, status: ApplicationStatus = ApplicationStatus.INTERESSE
) -> SavedOpportunity:
    opportunity = Opportunity(
        slug="bourse-x",
        title="Bourse X",
        key_date=TODAY + timedelta(days=days) if days is not None else None,
        key_date_label="Clôture des candidatures",
    )
    return SavedOpportunity(user_id=uuid.uuid4(), opportunity=opportunity, status=status)


# --- Règles des rappels ------------------------------------------------------------


@pytest.mark.parametrize(
    ("days", "threshold"),
    [(30, "j30"), (8, "j30"), (7, "j7"), (2, "j7"), (1, "j1"), (0, "j1")],
)
def test_reminder_uses_the_closest_threshold(days: int, threshold: str) -> None:
    reminder = deadline_reminder(_saved(days), TODAY)
    assert reminder is not None
    assert reminder.dedupe_key is not None and reminder.dedupe_key.endswith(threshold)
    assert reminder.link == "/bourses/bourse-x"


def test_reminder_wording() -> None:
    tomorrow = deadline_reminder(_saved(1), TODAY)
    assert tomorrow is not None
    assert tomorrow.title == "Bourse X : clôture des candidatures demain"
    later = deadline_reminder(_saved(12), TODAY)
    assert later is not None and later.title.endswith("dans 12 jours")


@pytest.mark.parametrize("days", [31, -1, None])
def test_no_reminder_out_of_range(days: int | None) -> None:
    assert deadline_reminder(_saved(days), TODAY) is None


@pytest.mark.parametrize("status", [ApplicationStatus.DEPOSEE, ApplicationStatus.ACCEPTEE])
def test_no_reminder_once_application_is_done(status: ApplicationStatus) -> None:
    assert deadline_reminder(_saved(3, status), TODAY) is None


# --- API ----------------------------------------------------------------------------


async def _login(client: AsyncClient, email: str, role: str, name: str) -> dict[str, str]:
    account = {"email": email, "password": "motdepasse-solide", "full_name": name, "role": role}
    assert (await client.post("/api/v1/auth/register", json=account)).status_code == 201
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": account["password"]}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _notifications(client: AsyncClient, headers: dict[str, str]) -> list[dict[str, object]]:
    response = await client.get("/api/v1/notifications", headers=headers)
    assert response.status_code == 200, response.text
    return list(response.json())


async def _unread(client: AsyncClient, headers: dict[str, str]) -> int:
    response = await client.get("/api/v1/notifications/unread-count", headers=headers)
    return int(response.json()["unread"])


async def test_family_events_notify_the_other_side(client: AsyncClient) -> None:
    student = await _login(client, "eleve@example.com", "bachelier", "Aïcha")
    parent = await _login(client, "parent@example.com", "parent", "Moussa")

    await client.post(
        "/api/v1/family/requests", headers=parent, json={"student_email": "eleve@example.com"}
    )
    # Renvoyer la même demande ne notifie pas une seconde fois.
    await client.post(
        "/api/v1/family/requests", headers=parent, json={"student_email": "eleve@example.com"}
    )
    [request] = await _notifications(client, student)
    assert request["kind"] == "demande_acces" and request["link"] == "/famille"
    assert "Moussa" in str(request["title"])

    [link] = (await client.get("/api/v1/family/parents", headers=student)).json()
    await client.post(f"/api/v1/family/parents/{link['id']}/accept", headers=student)
    await client.post(f"/api/v1/family/parents/{link['id']}/revoke", headers=student)

    kinds = [n["kind"] for n in await _notifications(client, parent)]
    assert sorted(kinds) == ["acces_accepte", "acces_retire"]
    assert await _unread(client, parent) == 2


async def test_unknown_email_request_notifies_nobody(client: AsyncClient) -> None:
    parent = await _login(client, "parent@example.com", "parent", "Moussa")
    await client.post(
        "/api/v1/family/requests", headers=parent, json={"student_email": "personne@example.com"}
    )
    assert await _notifications(client, parent) == []


async def test_mark_read_and_privacy(client: AsyncClient) -> None:
    student = await _login(client, "eleve@example.com", "bachelier", "Aïcha")
    parent = await _login(client, "parent@example.com", "parent", "Moussa")
    await client.post(
        "/api/v1/family/requests", headers=parent, json={"student_email": "eleve@example.com"}
    )
    [notification] = await _notifications(client, student)

    # Un autre utilisateur ne peut pas la marquer comme lue (404, pas 403).
    other = await client.post(f"/api/v1/notifications/{notification['id']}/read", headers=parent)
    assert other.status_code == 404

    read = await client.post(f"/api/v1/notifications/{notification['id']}/read", headers=student)
    assert read.status_code == 200 and read.json()["read_at"] is not None
    assert await _unread(client, student) == 0


async def test_read_all(client: AsyncClient) -> None:
    student = await _login(client, "eleve@example.com", "bachelier", "Aïcha")
    for index in range(2):
        parent = await _login(client, f"parent{index}@example.com", "parent", f"Parent {index}")
        await client.post(
            "/api/v1/family/requests", headers=parent, json={"student_email": "eleve@example.com"}
        )
    assert await _unread(client, student) == 2
    response = await client.post("/api/v1/notifications/read-all", headers=student)
    assert response.status_code == 204
    assert await _unread(client, student) == 0


@pytest.fixture
async def soon(session_factory: async_sessionmaker[AsyncSession]) -> None:
    today = date.today()
    dataset = {
        "sources": [{"key": "src", "title": "Source", "consulted_on": today}],
        "opportunities": [
            {
                "slug": "bourse-proche",
                "kind": "bourse",
                "title": "Bourse proche",
                "provider": "Agence",
                "key_date": today + timedelta(days=5),
                "key_date_label": "Clôture",
                "source": "src",
                "verified_on": today,
            }
        ],
    }
    async with session_factory() as session:
        await OpportunityService(session).import_dataset(OpportunityDataset.model_validate(dataset))


@pytest.mark.usefixtures("soon")
async def test_deadline_reminder_is_created_once(client: AsyncClient) -> None:
    student = await _login(client, "eleve@example.com", "bachelier", "Aïcha")
    await client.put("/api/v1/opportunities/bourse-proche/save", headers=student, json={})

    assert await _unread(client, student) == 1
    [reminder] = await _notifications(client, student)
    assert reminder["kind"] == "echeance" and reminder["link"] == "/bourses/bourse-proche"
    # Consultations suivantes : pas de doublon, même après lecture.
    await client.post("/api/v1/notifications/read-all", headers=student)
    assert len(await _notifications(client, student)) == 1
    assert await _unread(client, student) == 0
