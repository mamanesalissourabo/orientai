"""Opportunités : jeu de données, recherche, éligibilité par règles, suivi des candidatures."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.core.config import get_settings
from orientai.domain.catalog import CatalogService
from orientai.domain.catalog import load_dataset as load_catalog
from orientai.domain.opportunities import Opportunity, OpportunityService, assess, load_dataset
from orientai.domain.opportunities.schemas import EligibilityStatus, OpportunityDataset
from orientai.domain.opportunities.service import OpportunityDatasetError
from orientai.domain.profiles.models import StudentProfile

TODAY = date.today()

DATASET = {
    "sources": [{"key": "src", "title": "Source officielle", "consulted_on": TODAY}],
    "opportunities": [
        {
            "slug": "bourse-excellence",
            "kind": "bourse",
            "title": "Bourse d'excellence",
            "provider": "Agence des bourses",
            "min_average": 14,
            "current_year_bac": True,
            "nationalities": ["Niger"],
            "key_date": TODAY + timedelta(days=60),
            "key_date_label": "Clôture",
            "source": "src",
            "verified_on": TODAY,
        },
        {
            "slug": "bourse-maroc",
            "kind": "bourse",
            "title": "Bourse Maroc",
            "provider": "Coopération",
            "destination": "Maroc",
            "levels": ["licence", "master"],
            "other_conditions": ["Établissement public"],
            "source": "src",
            "verified_on": TODAY,
        },
        {
            "slug": "concours-ingenieurs",
            "kind": "concours",
            "title": "Concours école d'ingénieurs",
            "provider": "École",
            "destination": "Niger",
            "series": ["C", "D", "E", "F"],
            "key_date": TODAY - timedelta(days=10),
            "source": "src",
            "verified_on": TODAY,
        },
    ],
}


def _opportunity(**criteria: object) -> Opportunity:
    base: dict[str, object] = {
        "min_average": None,
        "series": [],
        "current_year_bac": False,
        "max_age": None,
        "nationalities": [],
        "other_conditions": [],
    }
    return Opportunity(**(base | criteria))


def _profile(**fields: object) -> StudentProfile:
    base: dict[str, object] = {"moyenne": None, "serie": None, "annee_bac": None}
    return StudentProfile(**(base | fields))


# --- Règles d'éligibilité ----------------------------------------------------------


def test_assess_eligible_with_conditions_to_confirm() -> None:
    result = assess(
        _opportunity(
            min_average=Decimal(14),
            current_year_bac=True,
            max_age=23,
            nationalities=["Niger"],
            other_conditions=["Activation obligatoire"],
        ),
        _profile(moyenne=Decimal("15.5"), annee_bac=TODAY.year),
    )
    assert result.status == EligibilityStatus.ELIGIBLE
    assert result.reasons == [] and result.missing == []
    assert result.to_confirm == [
        "Âge maximum : 23 ans",
        "Nationalité : Niger",
        "Activation obligatoire",
    ]


def test_assess_non_eligible_lists_every_failed_criterion() -> None:
    result = assess(
        # Valeurs telles que lues en base (Numeric(4, 2)) : zéros de fin compris.
        _opportunity(min_average=Decimal("14.00"), series=["C", "D"], current_year_bac=True),
        _profile(moyenne=Decimal("12.50"), serie="A4", annee_bac=TODAY.year - 1),
    )
    assert result.status == EligibilityStatus.NON_ELIGIBLE
    assert len(result.reasons) == 3
    assert result.reasons[0] == "Moyenne minimale de 14/20 (la tienne : 12,5)"


def test_assess_incomplete_profile() -> None:
    result = assess(_opportunity(min_average=Decimal(12), series=["D"]), _profile())
    assert result.status == EligibilityStatus.INCOMPLET
    assert result.missing == ["moyenne", "serie"]


def test_assess_letter_serie_covers_numbered_series() -> None:
    assert assess(_opportunity(series=["F"]), _profile(serie="F3")).status == "eligible"
    assert assess(_opportunity(series=["F3"]), _profile(serie="F2")).status == "non_eligible"


def test_assess_without_criteria_is_eligible() -> None:
    assert assess(_opportunity(), _profile()).status == EligibilityStatus.ELIGIBLE


# --- Jeu de données réel -------------------------------------------------------------


async def test_real_dataset_imports_after_catalog(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    settings = get_settings()
    dataset = load_dataset(settings.opportunities_dataset_dir)
    assert {
        "anab-bourse-excellence",
        "amci-bourse-maroc",
        "concours-emig-technicien-superieur",
    } <= {o.slug for o in dataset.opportunities}
    async with session_factory() as session:
        await CatalogService(session).import_dataset(load_catalog(settings.catalog_dataset_dir))
        report = await OpportunityService(session).import_dataset(dataset)
        assert report.opportunities == len(dataset.opportunities)
        # Idempotent : un second import met à jour sans dupliquer.
        await OpportunityService(session).import_dataset(dataset)
        emig = await OpportunityService(session).get("concours-emig-technicien-superieur")
        assert emig.institution is not None and emig.institution.slug == "emig"


async def test_import_requires_catalog_institution(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    data = DATASET | {"opportunities": [DATASET["opportunities"][0] | {"institution": "inconnue"}]}
    async with session_factory() as session:
        with pytest.raises(OpportunityDatasetError, match="inconnue"):
            await OpportunityService(session).import_dataset(
                OpportunityDataset.model_validate(data)
            )


async def test_import_rejects_unknown_source(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    data = {"opportunities": [DATASET["opportunities"][0]]}
    async with session_factory() as session:
        with pytest.raises(OpportunityDatasetError, match="src"):
            await OpportunityService(session).import_dataset(
                OpportunityDataset.model_validate(data)
            )


def test_dataset_rejects_duplicates(tmp_path: Path) -> None:
    entry = (
        "- slug: a\n  kind: bourse\n  title: A\n  provider: P\n  source: s\n"
        "  verified_on: 2026-01-01\n"
    )
    (tmp_path / "x.yaml").write_text("opportunities:\n" + entry + entry, encoding="utf-8")
    with pytest.raises(OpportunityDatasetError, match="double"):
        load_dataset(tmp_path)


# --- API -------------------------------------------------------------------------------


@pytest.fixture
async def opportunities(session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session:
        await OpportunityService(session).import_dataset(OpportunityDataset.model_validate(DATASET))


async def _login(client: AsyncClient, email: str, role: str = "bachelier") -> dict[str, str]:
    account = {"email": email, "password": "motdepasse-solide", "full_name": "Test", "role": role}
    assert (await client.post("/api/v1/auth/register", json=account)).status_code == 201
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": account["password"]}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def student(client: AsyncClient) -> dict[str, str]:
    headers = await _login(client, "eleve@example.com")
    response = await client.patch(
        "/api/v1/profiles/me/student",
        headers=headers,
        json={"serie": "D", "moyenne": 15, "annee_bac": TODAY.year},
    )
    assert response.status_code == 200, response.text
    return headers


async def _slugs(client: AsyncClient, headers: dict[str, str], **params: str) -> list[str]:
    response = await client.get("/api/v1/opportunities", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return [o["slug"] for o in response.json()]


@pytest.mark.usefixtures("opportunities")
async def test_search_filters(client: AsyncClient, student: dict[str, str]) -> None:
    every = ["bourse-excellence", "bourse-maroc", "concours-ingenieurs"]
    assert await _slugs(client, student) == every
    assert await _slugs(client, student, kind="concours") == ["concours-ingenieurs"]
    # Destination : les opportunités valables partout restent proposées.
    assert await _slugs(client, student, destination="maroc") == [
        "bourse-excellence",
        "bourse-maroc",
    ]
    # Sans niveau précisé, une opportunité reste proposée.
    assert await _slugs(client, student, level="master") == every
    assert await _slugs(client, student, level="bts_dts") == [
        "bourse-excellence",
        "concours-ingenieurs",
    ]
    assert await _slugs(client, student, serie="A4") == ["bourse-excellence", "bourse-maroc"]
    assert await _slugs(client, student, serie="F2") == every
    assert await _slugs(client, student, upcoming="true") == ["bourse-excellence"]
    assert await _slugs(client, student, q="maroc") == ["bourse-maroc"]


@pytest.mark.usefixtures("opportunities")
async def test_eligibility_is_computed_for_students_only(
    client: AsyncClient, student: dict[str, str]
) -> None:
    response = await client.get("/api/v1/opportunities/bourse-excellence", headers=student)
    detail = response.json()
    assert detail["eligibility"]["status"] == "eligible"
    assert detail["eligibility"]["to_confirm"] == ["Nationalité : Niger"]
    assert detail["criteria"]["min_average"] == "14.00"
    assert detail["key_date"]["passed"] is False
    assert detail["source"]["title"] == "Source officielle"

    parent = await _login(client, "parent@example.com", role="parent")
    response = await client.get("/api/v1/opportunities/bourse-excellence", headers=parent)
    assert response.json()["eligibility"] is None


@pytest.mark.usefixtures("opportunities")
async def test_unknown_opportunity_and_anonymous_access(
    client: AsyncClient, student: dict[str, str]
) -> None:
    assert (await client.get("/api/v1/opportunities/nope", headers=student)).status_code == 404
    assert (await client.get("/api/v1/opportunities")).status_code == 401


@pytest.mark.usefixtures("opportunities")
async def test_save_track_and_unsave(client: AsyncClient, student: dict[str, str]) -> None:
    url = "/api/v1/opportunities/{}/save"
    response = await client.put(url.format("bourse-maroc"), headers=student, json={})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "interesse"
    await client.put(url.format("concours-ingenieurs"), headers=student, json={})
    response = await client.put(
        url.format("bourse-excellence"),
        headers=student,
        json={"status": "en_preparation", "notes": "Relevés à certifier"},
    )
    assert response.json()["notes"] == "Relevés à certifier"

    saved = (await client.get("/api/v1/opportunities/saved", headers=student)).json()
    # Échéance la plus proche d'abord (même passée), sans date à la fin.
    assert [s["opportunity"]["slug"] for s in saved] == [
        "concours-ingenieurs",
        "bourse-excellence",
        "bourse-maroc",
    ]
    assert saved[1]["status"] == "en_preparation"
    assert saved[1]["opportunity"]["eligibility"]["status"] == "eligible"

    # Mise à jour du suivi : pas de doublon.
    await client.put(url.format("bourse-maroc"), headers=student, json={"status": "deposee"})
    saved = (await client.get("/api/v1/opportunities/saved", headers=student)).json()
    assert len(saved) == 3 and saved[2]["status"] == "deposee"

    assert (await client.delete(url.format("bourse-maroc"), headers=student)).status_code == 204
    assert (await client.delete(url.format("bourse-maroc"), headers=student)).status_code == 404
    saved = (await client.get("/api/v1/opportunities/saved", headers=student)).json()
    assert len(saved) == 2


@pytest.mark.usefixtures("opportunities")
async def test_tracking_is_private_and_reserved_to_students(
    client: AsyncClient, student: dict[str, str]
) -> None:
    await client.put("/api/v1/opportunities/bourse-maroc/save", headers=student, json={})
    other = await _login(client, "autre@example.com")
    assert (await client.get("/api/v1/opportunities/saved", headers=other)).json() == []

    parent = await _login(client, "parent@example.com", role="parent")
    response = await client.put("/api/v1/opportunities/bourse-maroc/save", headers=parent, json={})
    assert response.status_code == 403
    response = await client.put(
        "/api/v1/opportunities/bourse-maroc/save", headers=student, json={"status": "inconnu"}
    )
    assert response.status_code == 422
