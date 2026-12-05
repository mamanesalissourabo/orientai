"""Catalogue : import du jeu de données, recherche filtrée, fraîcheur des fiches."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.core.config import get_settings
from orientai.domain.catalog import CatalogService, load_dataset
from orientai.domain.catalog.schemas import CatalogDataset
from orientai.domain.catalog.service import CatalogDatasetError

RECENT = date.today() - timedelta(days=30)
OLD = date.today() - timedelta(days=800)

DATASET = {
    "sources": [
        {"key": "src-a", "title": "Site A", "consulted_on": RECENT},
        {"key": "src-b", "title": "Liste ministérielle", "consulted_on": OLD},
    ],
    "institutions": [
        {
            "slug": "ecole-ingenieurs",
            "name": "École d'ingénieurs",
            "acronym": "EI",
            "type": "public",
            "country": "Niger",
            "city": "Niamey",
            "source": "src-a",
            "verified_on": RECENT,
            "programs": [
                {
                    "name": "BTS Génie civil",
                    "level": "bts_dts",
                    "domain": "Génie civil",
                    "access_mode": "concours",
                    "series": ["C", "D", "E"],
                },
                {"name": "Cycle ingénieur", "level": "ingenieur", "domain": "Ingénierie"},
            ],
        },
        {
            "slug": "institut-gestion",
            "name": "Institut 100% Gestion",
            "type": "prive",
            "country": "Niger",
            "region": "Maradi",
            "city": "Maradi",
            "source": "src-b",
            "verified_on": OLD,
            "programs": [
                {
                    "name": "Licence Comptabilité",
                    "level": "licence",
                    "domain": "Gestion",
                    "series": ["G2", "D1"],
                },
            ],
        },
        {
            # Premier par ordre alphabétique, mais sans formation connue.
            "slug": "academie-alpha",
            "name": "Académie Alpha",
            "type": "prive",
            "country": "Niger",
            "city": "Niamey",
            "source": "src-b",
            "verified_on": RECENT,
        },
    ],
}


@pytest.fixture
async def catalog(session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session:
        await CatalogService(session).import_dataset(CatalogDataset.model_validate(DATASET))


@pytest.fixture
async def auth(client: AsyncClient) -> dict[str, str]:
    account = {"email": "e@example.com", "password": "motdepasse-solide", "full_name": "Élève"}
    await client.post("/api/v1/auth/register", json=account)
    response = await client.post(
        "/api/v1/auth/login", json={"email": account["email"], "password": account["password"]}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _get(client: AsyncClient, auth: dict[str, str], path: str, **params: str) -> list:  # type: ignore[type-arg]
    response = await client.get(f"/api/v1/catalog/{path}", headers=auth, params=params)
    assert response.status_code == 200, response.text
    return response.json()  # type: ignore[no-any-return]


def test_real_dataset_is_valid_and_sourced() -> None:
    dataset = load_dataset(get_settings().catalog_dataset_dir)
    slugs = {i.slug for i in dataset.institutions}
    assert {"emig", "enam", "uam", "upen-niamey"} <= slugs
    # Annuaire MESRI 2024-2025 : 216 établissements, dont 5 détaillés dans niger.yaml.
    assert len(slugs) == len(dataset.institutions) == 219
    escep = next(i for i in dataset.institutions if i.slug == "escep-niger")
    assert escep.type == "public"
    emig = next(i for i in dataset.institutions if i.slug == "emig")
    assert all(p.series == ["C", "D", "E", "F"] for p in emig.programs if p.level == "bts_dts")


def test_dataset_rejects_unknown_source(tmp_path: Path) -> None:
    (tmp_path / "x.yaml").write_text(
        "institutions:\n- slug: a\n  name: A\n  type: public\n  country: Niger\n"
        "  source: inconnue\n  verified_on: 2026-01-01\n",
        encoding="utf-8",
    )
    with pytest.raises(CatalogDatasetError, match="inconnue"):
        load_dataset(tmp_path)


@pytest.mark.usefixtures("catalog")
async def test_filter_institutions(client: AsyncClient, auth: dict[str, str]) -> None:
    all_ = await _get(client, auth, "institutions")
    # Les établissements dont les formations sont connues passent en tête.
    assert [i["slug"] for i in all_] == ["ecole-ingenieurs", "institut-gestion", "academie-alpha"]
    assert all_[0]["program_count"] == 2
    assert [i["slug"] for i in await _get(client, auth, "institutions", with_programs="true")] == [
        "ecole-ingenieurs",
        "institut-gestion",
    ]

    assert [i["slug"] for i in await _get(client, auth, "institutions", type="prive")] == [
        "institut-gestion",
        "academie-alpha",
    ]
    assert [i["slug"] for i in await _get(client, auth, "institutions", city="niamey")] == [
        "ecole-ingenieurs",
        "academie-alpha",
    ]
    assert [i["slug"] for i in await _get(client, auth, "institutions", region="maradi")] == [
        "institut-gestion"
    ]
    assert [i["slug"] for i in await _get(client, auth, "institutions", serie="E")] == [
        "ecole-ingenieurs"
    ]


@pytest.mark.usefixtures("catalog")
async def test_serie_filter_is_exact(client: AsyncClient, auth: dict[str, str]) -> None:
    # « D » ne doit pas correspondre à « D1 », ni « G » à « G2 ».
    assert [p["name"] for p in await _get(client, auth, "programs", serie="D")] == [
        "BTS Génie civil"
    ]
    assert await _get(client, auth, "programs", serie="G") == []
    assert [p["name"] for p in await _get(client, auth, "programs", serie="G2")] == [
        "Licence Comptabilité"
    ]


@pytest.mark.usefixtures("catalog")
async def test_search_treats_wildcards_literally(client: AsyncClient, auth: dict[str, str]) -> None:
    assert [i["slug"] for i in await _get(client, auth, "institutions", q="100%")] == [
        "institut-gestion"
    ]
    assert await _get(client, auth, "institutions", q="_") == []


@pytest.mark.usefixtures("catalog")
async def test_institution_detail_with_source_and_freshness(
    client: AsyncClient, auth: dict[str, str]
) -> None:
    fresh = await client.get("/api/v1/catalog/institutions/ecole-ingenieurs", headers=auth)
    body = fresh.json()
    assert body["source"]["title"] == "Site A"
    assert body["freshness"]["stale"] is False
    assert [p["name"] for p in body["programs"]] == ["BTS Génie civil", "Cycle ingénieur"]
    assert body["programs"][0]["institution_slug"] == "ecole-ingenieurs"

    old = (await client.get("/api/v1/catalog/institutions/institut-gestion", headers=auth)).json()
    assert old["freshness"]["stale"] is True  # vérification de plus d'un an : « à vérifier »

    missing = await client.get("/api/v1/catalog/institutions/inconnu", headers=auth)
    assert missing.status_code == 404


@pytest.mark.usefixtures("catalog")
async def test_programs_filters_and_pagination(client: AsyncClient, auth: dict[str, str]) -> None:
    assert [p["name"] for p in await _get(client, auth, "programs", level="ingenieur")] == [
        "Cycle ingénieur"
    ]
    assert len(await _get(client, auth, "programs", limit="1")) == 1
    assert len(await _get(client, auth, "programs", limit="1", offset="2")) == 1
    bad = await client.get("/api/v1/catalog/programs", headers=auth, params={"serie": "Z"})
    assert bad.status_code == 422


async def test_import_is_idempotent_and_replaces_programs(
    session_factory: async_sessionmaker[AsyncSession], client: AsyncClient, auth: dict[str, str]
) -> None:
    async with session_factory() as session:
        service = CatalogService(session)
        await service.import_dataset(CatalogDataset.model_validate(DATASET))
        updated = {**DATASET, "institutions": [{**DATASET["institutions"][0], "programs": []}]}
        report = await service.import_dataset(CatalogDataset.model_validate(updated))
    assert report.programs == 0
    institutions = await _get(client, auth, "institutions")
    assert len(institutions) == len(DATASET["institutions"])  # pas de doublon
    ecole = next(i for i in institutions if i["slug"] == "ecole-ingenieurs")
    assert ecole["program_count"] == 0


async def test_catalog_requires_authentication(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/catalog/institutions")).status_code == 401
