"""Profils bachelier et parent : accès par rôle, mise à jour partielle, pont vers l'agent."""

from decimal import Decimal

import pytest
from httpx import AsyncClient

from orientai.domain.profiles import StudentProfile, to_funnel_profile
from orientai.domain.profiles.models import Aisance

STUDENT_URL = "/api/v1/profiles/me/student"
PARENT_URL = "/api/v1/profiles/me/parent"


async def _login_as(client: AsyncClient, role: str, email: str) -> dict[str, str]:
    account = {"email": email, "password": "motdepasse-solide", "full_name": "Test", "role": role}
    assert (await client.post("/api/v1/auth/register", json=account)).status_code == 201
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": account["password"]}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def student(client: AsyncClient) -> dict[str, str]:
    return await _login_as(client, "bachelier", "eleve@example.com")


@pytest.fixture
async def parent(client: AsyncClient) -> dict[str, str]:
    return await _login_as(client, "parent", "parent@example.com")


async def test_new_student_profile_is_empty(client: AsyncClient, student: dict[str, str]) -> None:
    response = await client.get(STUDENT_URL, headers=student)
    assert response.status_code == 200
    body = response.json()
    assert body["serie"] is None
    assert body["matieres_preferees"] == []
    assert body["resultats"] == []
    assert body["completion"] == 0


async def test_patch_updates_only_sent_fields(client: AsyncClient, student: dict[str, str]) -> None:
    await client.patch(STUDENT_URL, headers=student, json={"serie": "série d", "moyenne": 13.5})
    response = await client.patch(
        STUDENT_URL,
        headers=student,
        json={"matieres_preferees": ["SVT", " Maths ", "SVT", ""], "aisance_maths": "a_l_aise"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["serie"] == "D"  # normalisée
    assert Decimal(body["moyenne"]) == Decimal("13.5")  # conservée
    assert body["matieres_preferees"] == ["SVT", "Maths"]  # nettoyée, sans doublon
    assert body["completion"] == 50  # 4 informations clés sur 8


async def test_patch_null_clears_value(client: AsyncClient, student: dict[str, str]) -> None:
    await client.patch(STUDENT_URL, headers=student, json={"serie": "C", "centres_interet": ["IA"]})
    body = (
        await client.patch(
            STUDENT_URL, headers=student, json={"serie": None, "centres_interet": None}
        )
    ).json()
    assert body["serie"] is None
    assert body["centres_interet"] == []


@pytest.mark.parametrize(
    "payload",
    [{"serie": "Z"}, {"moyenne": 21}, {"moyenne": -1}, {"budget_mensuel_fcfa": -5}, {"inconnu": 1}],
)
async def test_invalid_profile_values_rejected(
    client: AsyncClient,
    student: dict[str, str],
    payload: dict,  # type: ignore[type-arg]
) -> None:
    response = await client.patch(STUDENT_URL, headers=student, json=payload)
    assert response.status_code == 422


async def test_replace_school_results(client: AsyncClient, student: dict[str, str]) -> None:
    results = [
        {"matiere": "Maths", "note": 14},
        {"matiere": "SVT", "note": 16.5},
        {"matiere": "Maths", "note": 15},  # doublon : la dernière note l'emporte
    ]
    body = (await client.put(f"{STUDENT_URL}/results", headers=student, json=results)).json()
    assert [(r["matiere"], Decimal(r["note"])) for r in body["resultats"]] == [
        ("Maths", Decimal(15)),
        ("SVT", Decimal("16.5")),
    ]
    body = (
        await client.put(
            f"{STUDENT_URL}/results", headers=student, json=[{"matiere": "PC", "note": 12}]
        )
    ).json()
    assert [r["matiere"] for r in body["resultats"]] == ["PC"]


async def test_profiles_are_reserved_to_their_role(
    client: AsyncClient, student: dict[str, str], parent: dict[str, str]
) -> None:
    assert (await client.get(PARENT_URL, headers=student)).status_code == 403
    assert (await client.get(STUDENT_URL, headers=parent)).status_code == 403
    assert (await client.get(STUDENT_URL)).status_code == 401


async def test_parent_profile(client: AsyncClient, parent: dict[str, str]) -> None:
    assert (await client.get(PARENT_URL, headers=parent)).json() == {"lien": None}
    response = await client.patch(PARENT_URL, headers=parent, json={"lien": "mere"})
    assert response.json() == {"lien": "mere"}
    assert (
        await client.patch(PARENT_URL, headers=parent, json={"lien": "voisin"})
    ).status_code == 422


def test_saved_profile_feeds_the_agent() -> None:
    profile = StudentProfile(
        serie="D",
        moyenne=Decimal("13.50"),
        matieres_preferees=["SVT"],
        centres_interet=[],
        pays_envisages=[],
        aisance_maths=Aisance.A_L_AISE,
        budget_mensuel_fcfa=150000,
    )
    funnel = to_funnel_profile(profile)
    assert funnel.serie == "D"
    assert funnel.moyenne == "13,5/20"
    assert funnel.aisance_maths == "a_l_aise"
    assert funnel.budget == "150 000 FCFA par mois"
    assert "Série du bac : D" in funnel.summary()
