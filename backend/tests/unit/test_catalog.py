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
            "slug": "ma-encg",
            "name": "Écoles Nationales de Commerce et de Gestion",
            "type": "public",
            "country": "Maroc",
            "description": "Villes : Tanger, Settat, Agadir.",
            "cities": ["Tanger", "Settat", "Agadir", "Fès"],
            "source": "src-a",
            "verified_on": RECENT,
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
    assert len(slugs) == len(dataset.institutions)
    by_country = {
        c: [i for i in dataset.institutions if i.country == c] for c in ("Niger", "Maroc")
    }
    # Annuaire MESRI 2024-2025 : 216 établissements, dont 5 détaillés dans niger.yaml.
    assert len(by_country["Niger"]) == 219
    # Maroc : 46 types d'établissements publics (AMCI), ENSA et ENSAM, 12 universités et
    # 123 établissements privés.
    assert len(by_country["Maroc"]) == 183
    # France : liste MESR des principaux établissements, hors 4 écoles situées à l'étranger.
    france = [i for i in dataset.institutions if i.country == "France"]
    assert len(france) == 241 and all(i.region for i in france)
    universities = [i for i in france if i.programs]
    assert len(universities) == 70 and all(i.type == "public" for i in universities)
    public = [i for i in by_country["Maroc"] if i.source == "amci-repertoire-2025-2026"]
    assert len(public) == 46 and all(i.type == "public" for i in public)
    # Privé : filières accréditées (liste 2024-2025) rattachées aux établissements autorisés.
    accredited = [
        p
        for i in by_country["Maroc"]
        if i.type == "prive"
        for p in i.programs
        if p.source == "mesrsi-filieres-accreditees-2024-2025"
    ]
    assert len(accredited) > 400
    assert all("accréditation jusqu'à la fin" in (p.admission_notes or "") for p in accredited)
    ensa = next(i for i in by_country["Maroc"] if i.slug == "ma-ensa")
    assert len(ensa.cities) == 13 and ensa.valid_until == date(2027, 8, 31)
    # Fiche multi-villes : villes propres (sans précision entre parenthèses) pour le filtre.
    flal = next(i for i in public if i.slug == "ma-flal")
    assert flal.city is None and flal.cities == ["Agadir", "Kenitra"]
    assert all(i.programs and i.valid_until == date(2026, 8, 31) for i in public)
    medecine = next(p for i in public if i.slug == "ma-fmph" for p in i.programs)
    assert medecine.duration_years == 7 and medecine.series == ["C", "D"]
    escep = next(i for i in dataset.institutions if i.slug == "escep-niger")
    assert escep.type == "public"
    emig = next(i for i in dataset.institutions if i.slug == "emig")
    assert all(p.series == ["C", "D", "E", "F"] for p in emig.programs if p.level == "bts_dts")
    # Privé nigérien : offres de la liste MESRI de décembre 2017, signalées comme à vérifier.
    listed = {
        i.slug: [p for p in i.programs if p.source == "mesri-liste-esp-2017"]
        for i in by_country["Niger"]
    }
    assert sum(1 for ps in listed.values() if ps) > 100
    assert all("à vérifier" in (p.admission_notes or "") for ps in listed.values() for p in ps)
    escae = {(p.level, p.name) for p in listed["escae-niamey"]}
    assert ("master", "Master professionnel en Assurance") in escae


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
    assert [i["slug"] for i in all_] == [
        "ecole-ingenieurs",
        "institut-gestion",
        "academie-alpha",
        "ma-encg",
    ]
    assert all_[0]["program_count"] == 2
    assert [i["slug"] for i in await _get(client, auth, "institutions", with_programs="true")] == [
        "ecole-ingenieurs",
        "institut-gestion",
    ]

    assert [i["slug"] for i in await _get(client, auth, "institutions", country="maroc")] == [
        "ma-encg"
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
async def test_search_by_city_includes_grouped_institutions(
    client: AsyncClient, auth: dict[str, str]
) -> None:
    # Une fiche regroupant plusieurs villes est trouvée par l'une d'elles.
    assert [i["slug"] for i in await _get(client, auth, "institutions", q="agadir")] == ["ma-encg"]
    assert [i["slug"] for i in await _get(client, auth, "institutions", q="maradi")] == [
        "institut-gestion"
    ]


@pytest.mark.usefixtures("catalog")
async def test_city_filter_matches_grouped_institutions(
    client: AsyncClient, auth: dict[str, str]
) -> None:
    assert [i["slug"] for i in await _get(client, auth, "institutions", city="Agadir")] == [
        "ma-encg"
    ]
    # Ville accentuée, casse ignorée ; « Fès » ne correspond pas à une ville qui la contient.
    found = await _get(client, auth, "institutions", city="fès")
    assert [i["slug"] for i in found] == ["ma-encg"]
    assert found[0]["cities"] == ["Tanger", "Settat", "Agadir", "Fès"]
    assert await _get(client, auth, "institutions", city="Fè") == []


@pytest.mark.usefixtures("catalog")
async def test_list_cities_by_country(client: AsyncClient, auth: dict[str, str]) -> None:
    assert await _get(client, auth, "cities", country="Maroc") == [
        "Agadir",
        "Fès",
        "Settat",
        "Tanger",
    ]
    assert "Niamey" in await _get(client, auth, "cities")


@pytest.mark.usefixtures("catalog")
async def test_list_regions_by_country(client: AsyncClient, auth: dict[str, str]) -> None:
    assert await _get(client, auth, "regions", country="Niger") == ["Maradi"]
    assert await _get(client, auth, "regions", country="Maroc") == []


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
