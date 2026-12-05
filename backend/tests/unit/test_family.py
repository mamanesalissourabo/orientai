"""Relation parent-bachelier : demande, décision, consultation, révocation."""

import uuid

import pytest
from httpx import AsyncClient

from orientai.domain.family.service import MAX_PENDING_REQUESTS

STUDENT_EMAIL = "eleve@example.com"


async def _login_as(client: AsyncClient, role: str, email: str) -> dict[str, str]:
    account = {"email": email, "password": "motdepasse-solide", "full_name": email, "role": role}
    assert (await client.post("/api/v1/auth/register", json=account)).status_code == 201
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": account["password"]}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def student(client: AsyncClient) -> dict[str, str]:
    headers = await _login_as(client, "bachelier", STUDENT_EMAIL)
    await client.patch("/api/v1/profiles/me/student", headers=headers, json={"serie": "D"})
    return headers


@pytest.fixture
async def parent(client: AsyncClient) -> dict[str, str]:
    return await _login_as(client, "parent", "parent@example.com")


async def _request(client: AsyncClient, parent: dict[str, str], email: str = STUDENT_EMAIL) -> int:
    response = await client.post(
        "/api/v1/family/requests", headers=parent, json={"student_email": email}
    )
    return response.status_code


async def _pending_link_id(client: AsyncClient, student: dict[str, str]) -> str:
    links = (await client.get("/api/v1/family/parents", headers=student)).json()
    return str(links[0]["id"])


async def test_full_scenario_request_accept_view_revoke(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    assert await _request(client, parent) == 202

    # Avant acceptation : le parent ne connaît ni l'identité ni le profil de l'élève.
    [link] = (await client.get("/api/v1/family/children", headers=parent)).json()
    assert link["status"] == "en_attente"
    assert link["student_id"] is None and link["student_name"] is None

    # Le bachelier voit qui demande l'accès, puis accepte.
    [incoming] = (await client.get("/api/v1/family/parents", headers=student)).json()
    assert incoming["parent_email"] == "parent@example.com"
    accepted = await client.post(f"/api/v1/family/parents/{incoming['id']}/accept", headers=student)
    assert accepted.json()["status"] == "acceptee"

    [link] = (await client.get("/api/v1/family/children", headers=parent)).json()
    student_id = link["student_id"]
    profile = await client.get(f"/api/v1/family/children/{student_id}/profile", headers=parent)
    assert profile.status_code == 200
    assert profile.json()["serie"] == "D"

    # Révocation : le parent perd immédiatement l'accès.
    revoked = await client.post(f"/api/v1/family/parents/{incoming['id']}/revoke", headers=student)
    assert revoked.json()["status"] == "revoquee"
    profile = await client.get(f"/api/v1/family/children/{student_id}/profile", headers=parent)
    assert profile.status_code == 404


async def test_unknown_email_gives_same_answer(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    known = await client.post(
        "/api/v1/family/requests", headers=parent, json={"student_email": STUDENT_EMAIL}
    )
    unknown = await client.post(
        "/api/v1/family/requests", headers=parent, json={"student_email": "personne@example.com"}
    )
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    # Les deux demandes figurent dans la liste, sous la même forme : rien ne trahit
    # l'existence (ou non) d'un compte.
    links = (await client.get("/api/v1/family/children", headers=parent)).json()
    shapes = {
        link["requested_email"]: {
            k: v for k, v in link.items() if k not in ("id", "requested_at", "requested_email")
        }
        for link in links
    }
    assert shapes.keys() == {STUDENT_EMAIL, "personne@example.com"}
    assert shapes[STUDENT_EMAIL] == shapes["personne@example.com"]


async def test_cannot_target_a_parent_account(client: AsyncClient, parent: dict[str, str]) -> None:
    other = await _login_as(client, "parent", "autre-parent@example.com")
    assert await _request(client, parent, "AUTRE-parent@example.com") == 202
    [link] = (await client.get("/api/v1/family/children", headers=parent)).json()
    assert link["status"] == "en_attente" and link["requested_email"] == "autre-parent@example.com"
    # L'autre parent n'a rien à accepter (et n'y a pas accès).
    assert (await client.get("/api/v1/family/parents", headers=other)).status_code == 403


async def test_request_before_student_signs_up(client: AsyncClient, parent: dict[str, str]) -> None:
    assert await _request(client, parent, "futur@example.com") == 202
    # Le bachelier s'inscrit ensuite avec cet e-mail : la demande lui parvient.
    student = await _login_as(client, "bachelier", "futur@example.com")
    [incoming] = (await client.get("/api/v1/family/parents", headers=student)).json()
    assert incoming["parent_email"] == "parent@example.com"
    await client.post(f"/api/v1/family/parents/{incoming['id']}/accept", headers=student)
    [link] = (await client.get("/api/v1/family/children", headers=parent)).json()
    assert link["status"] == "acceptee" and link["student_name"] == "futur@example.com"


async def test_request_is_idempotent_and_reopens_after_refusal(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    await _request(client, parent)
    await _request(client, parent)
    assert len((await client.get("/api/v1/family/parents", headers=student)).json()) == 1

    link_id = await _pending_link_id(client, student)
    await client.post(f"/api/v1/family/parents/{link_id}/refuse", headers=student)
    await _request(client, parent)
    [link] = (await client.get("/api/v1/family/parents", headers=student)).json()
    assert link["status"] == "en_attente"
    assert link["responded_at"] is None


async def test_invalid_transitions_conflict(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    await _request(client, parent)
    link_id = await _pending_link_id(client, student)
    # On ne révoque pas une demande en attente : on la refuse.
    assert (
        await client.post(f"/api/v1/family/parents/{link_id}/revoke", headers=student)
    ).status_code == 409
    await client.post(f"/api/v1/family/parents/{link_id}/accept", headers=student)
    assert (
        await client.post(f"/api/v1/family/parents/{link_id}/accept", headers=student)
    ).status_code == 409


async def test_parent_can_withdraw(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    await _request(client, parent)
    [link] = (await client.get("/api/v1/family/children", headers=parent)).json()
    response = await client.post(f"/api/v1/family/children/{link['id']}/withdraw", headers=parent)
    assert response.json()["status"] == "revoquee"


async def test_other_users_links_are_not_found(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    await _request(client, parent)
    link_id = await _pending_link_id(client, student)
    other_student = await _login_as(client, "bachelier", "autre@example.com")
    response = await client.post(f"/api/v1/family/parents/{link_id}/accept", headers=other_student)
    assert response.status_code == 404  # et non 403
    response = await client.post(
        f"/api/v1/family/parents/{uuid.uuid4()}/accept", headers=other_student
    )
    assert response.status_code == 404


async def test_profile_of_unlinked_student_is_not_found(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    await _request(client, parent)  # en attente : pas encore d'accès
    me = (await client.get("/api/v1/users/me", headers=student)).json()
    response = await client.get(f"/api/v1/family/children/{me['id']}/profile", headers=parent)
    assert response.status_code == 404


async def test_roles_are_enforced(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    assert await _request(client, student) == 403
    assert (await client.get("/api/v1/family/parents", headers=parent)).status_code == 403


async def test_pending_requests_are_capped(client: AsyncClient, parent: dict[str, str]) -> None:
    for index in range(MAX_PENDING_REQUESTS):
        await _login_as(client, "bachelier", f"eleve{index}@example.com")
        assert await _request(client, parent, f"eleve{index}@example.com") == 202
    assert await _request(client, parent, "inconnu@example.com") == 409
    # Renvoyer une demande déjà en attente reste sans effet, même au plafond.
    assert await _request(client, parent, "eleve0@example.com") == 202
