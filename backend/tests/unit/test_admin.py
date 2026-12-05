"""Back-office : fraîcheur lue dans les YAML, imports journalisés, ingestion en fond."""

import asyncio
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.core.config import Settings
from orientai.core.errors import ConflictError, ServiceUnavailableError
from orientai.domain.admin.freshness import FreshnessScanner, FreshnessStatus, ItemKind
from orientai.domain.admin.models import MaintenanceRun, RunKind, RunStatus
from orientai.domain.admin.service import IngestionManager
from orientai.domain.catalog.models import Institution
from orientai.domain.users.models import Role, User, UserRole
from orientai.rag.ingest import IngestReport

TODAY = date.today()
OLD = TODAY - timedelta(days=400)  # au-delà du seuil (365 j)
SOON = TODAY - timedelta(days=330)  # « bientôt » (fenêtre de 60 j)


def _write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def _institution(slug: str, verified_on: date) -> dict[str, Any]:
    return {
        "slug": slug,
        "name": slug.upper(),
        "type": "public",
        "country": "Niger",
        "source": "src",
        "verified_on": verified_on,
    }


@pytest.fixture
def kb(tmp_path: Path) -> Path:
    root = tmp_path / "knowledge_base"
    (root / "fiches").mkdir(parents=True)
    (root / "fiches" / "bourses.md").write_text("# Bourses", encoding="utf-8")
    _write(
        root / "metadata.yaml",
        {
            "sources": [
                {
                    "file": "fiches/bourses.md",
                    "type": "bourse",
                    "country": "Niger",
                    "source": "https://anab.ne",
                    "date": OLD.strftime("%Y-%m"),
                },
                {
                    "file": "fiches/bourses.md",
                    "type": "bourse",
                    "country": "Niger",
                    "source": "ANAB",
                    "date": "bientôt",
                },
            ]
        },
    )
    _write(
        root / "datasets" / "catalog" / "niger.yaml",
        {
            "sources": [{"key": "src", "title": "Annuaire", "consulted_on": TODAY}],
            "institutions": [
                _institution("emig", OLD),
                _institution("uam", SOON),
                _institution("ensp", TODAY),
            ],
        },
    )
    _write(root / "datasets" / "opportunities" / "o.yaml", {"opportunities": []})
    return root


@pytest.fixture
def settings(kb: Path) -> Settings:
    return Settings(
        app_env="test",
        database_url="sqlite+aiosqlite://",
        log_level="WARNING",
        agent_enabled=False,
        scheduler_enabled=False,
        knowledge_base_path=str(kb),
        catalog_dataset_path=str(kb / "datasets" / "catalog"),
        opportunities_dataset_path=str(kb / "datasets" / "opportunities"),
    )


# --- Fraîcheur --------------------------------------------------------------------


def test_scanner_reads_reference_files(kb: Path) -> None:
    scan = FreshnessScanner(
        kb,
        kb / "datasets" / "catalog",
        kb / "datasets" / "opportunities",
        stale_after_days=365,
        warn_days=60,
    ).scan()
    status = {(i.kind, i.key): i.status for i in scan.items}
    assert status[(ItemKind.ETABLISSEMENT, "emig")] is FreshnessStatus.A_VERIFIER
    assert status[(ItemKind.ETABLISSEMENT, "uam")] is FreshnessStatus.BIENTOT
    assert status[(ItemKind.ETABLISSEMENT, "ensp")] is FreshnessStatus.OK
    assert status[(ItemKind.DOCUMENT, "fiches/bourses.md")] is FreshnessStatus.A_VERIFIER
    emig = next(i for i in scan.items if i.key == "emig")
    assert emig.file == "datasets/catalog/niger.yaml"  # le fichier à corriger
    # Date illisible : signalée, sans faire échouer le rapport.
    assert any("date illisible" in e for e in scan.errors)


def test_scanner_reports_invalid_files(kb: Path) -> None:
    (kb / "datasets" / "catalog" / "casse.yaml").write_text("institutions: [{slug: x}]", "utf-8")
    scan = FreshnessScanner(
        kb,
        kb / "datasets" / "catalog",
        kb / "datasets" / "opportunities",
        stale_after_days=365,
        warn_days=60,
    ).scan()
    assert any(e.startswith("casse.yaml") for e in scan.errors)
    assert any(i.key == "emig" for i in scan.items)  # les autres fichiers restent lus


# --- API -------------------------------------------------------------------------


async def _login(client: AsyncClient, email: str) -> dict[str, str]:
    account = {"email": email, "password": "motdepasse-solide", "full_name": "Admin"}
    await client.post("/api/v1/auth/register", json=account)
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": account["password"]}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def admin(
    client: AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> dict[str, str]:
    await _login(client, "admin@example.com")
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "admin@example.com"))
        assert user is not None
        session.add(UserRole(user_id=user.id, role=Role.ADMIN))
        await session.commit()
    return await _login_again(client)


async def _login_again(client: AsyncClient) -> dict[str, str]:
    # Nouveau jeton : les rôles y sont inscrits à la connexion.
    response = await client.post(
        "/api/v1/auth/login", json={"email": "admin@example.com", "password": "motdepasse-solide"}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def test_admin_routes_are_reserved(client: AsyncClient) -> None:
    student = await _login(client, "eleve@example.com")
    assert (await client.get("/api/v1/admin/overview", headers=student)).status_code == 403
    assert (
        await client.post("/api/v1/admin/imports/catalogue", headers=student)
    ).status_code == 403


async def test_import_is_journaled_and_detects_changes(
    client: AsyncClient,
    admin: dict[str, str],
    kb: Path,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    def catalogue(overview: dict[str, Any]) -> dict[str, Any]:
        return next(d for d in overview["datasets"] if d["kind"] == "catalogue")

    before = (await client.get("/api/v1/admin/overview", headers=admin)).json()
    assert catalogue(before)["changed"] and catalogue(before)["last_run"] is None
    counts = {c["kind"]: c for c in before["freshness"]}
    assert counts["etablissement"] == {
        "kind": "etablissement",
        "total": 3,
        "a_verifier": 1,
        "bientot": 1,
    }

    run = await client.post("/api/v1/admin/imports/catalogue", headers=admin)
    assert run.status_code == 200, run.text
    assert run.json()["status"] == "reussi" and run.json()["summary"]["institutions"] == 3
    assert run.json()["finished_at"] >= run.json()["started_at"]
    assert not catalogue((await client.get("/api/v1/admin/overview", headers=admin)).json())[
        "changed"
    ]

    # Un YAML modifié (ex. fiche revérifiée) est signalé jusqu'au prochain import.
    path = kb / "datasets" / "catalog" / "niger.yaml"
    path.write_text(path.read_text("utf-8").replace(OLD.isoformat(), TODAY.isoformat()), "utf-8")
    assert catalogue((await client.get("/api/v1/admin/overview", headers=admin)).json())["changed"]
    await client.post("/api/v1/admin/imports/catalogue", headers=admin)
    async with session_factory() as session:
        emig = await session.scalar(select(Institution).where(Institution.slug == "emig"))
        assert emig is not None and emig.verified_on == TODAY


async def test_invalid_dataset_changes_nothing(
    client: AsyncClient,
    admin: dict[str, str],
    kb: Path,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    (kb / "datasets" / "catalog" / "casse.yaml").write_text(
        yaml.safe_dump({"institutions": [_institution("x", TODAY) | {"source": "inconnue"}]}),
        "utf-8",
    )
    response = await client.post("/api/v1/admin/imports/catalogue", headers=admin)
    assert response.status_code == 422
    assert "rien n'a été modifié" in response.json()["error"]["message"]
    async with session_factory() as session:
        assert await session.scalar(select(Institution)) is None
    [run] = (await client.get("/api/v1/admin/runs", headers=admin)).json()
    assert run["status"] == "echec" and run["error"]


async def test_freshness_filters(client: AsyncClient, admin: dict[str, str]) -> None:
    response = await client.get(
        "/api/v1/admin/freshness", headers=admin, params={"status": "a_verifier"}
    )
    keys = [(i["kind"], i["key"]) for i in response.json()]
    assert ("etablissement", "emig") in keys and ("etablissement", "uam") not in keys
    only = await client.get("/api/v1/admin/freshness", headers=admin, params={"kind": "document"})
    assert {i["kind"] for i in only.json()} == {"document"}


async def test_ingestion_requires_a_manager(client: AsyncClient, admin: dict[str, str]) -> None:
    # Serveur sans base configurée au démarrage : pas de gestionnaire d'ingestion.
    response = await client.post("/api/v1/admin/ingestion", headers=admin)
    assert response.status_code == 503


# --- Ingestion en arrière-plan -------------------------------------------------------


async def test_ingestion_runs_in_background(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    release = asyncio.Event()

    async def fake_ingest(*_: object, on_progress: Any = None, **__: object) -> IngestReport:
        on_progress(5, 10)
        await release.wait()
        return IngestReport("orientai_kb_1", sources=1, chunks=10)

    monkeypatch.setattr("orientai.rag.ingest.ingest_knowledge_base", fake_ingest)
    manager = IngestionManager(session_factory, settings)

    with pytest.raises(ServiceUnavailableError):
        await manager.start(None, None)  # assistant désactivé : pas d'index à reconstruire

    run = await manager.start(SimpleNamespace(store=None, embedder=None), None)
    await asyncio.sleep(0)
    assert manager.running and manager.progress is not None and manager.progress.total == 10
    with pytest.raises(ConflictError):
        await manager.start(SimpleNamespace(store=None, embedder=None), None)

    release.set()
    await manager.wait()
    async with session_factory() as session:
        stored = await session.get(MaintenanceRun, run.id)
        assert stored is not None and stored.status is RunStatus.REUSSI
        assert stored.summary["chunks"] == 10 and stored.kind is RunKind.INGESTION


async def test_interrupted_ingestion_is_closed_at_startup(
    settings: Settings, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    async with session_factory() as session:
        session.add(MaintenanceRun(kind=RunKind.INGESTION))
        await session.commit()
    await IngestionManager(session_factory, settings).close_interrupted()
    async with session_factory() as session:
        run = await session.scalar(select(MaintenanceRun))
        assert (
            run is not None and run.status is RunStatus.ECHEC and "redémarrage" in (run.error or "")
        )


async def test_ingestion_endpoint(
    app: FastAPI,
    client: AsyncClient,
    admin: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def fake_ingest(*_: object, **__: object) -> IngestReport:
        raise RuntimeError("Qdrant injoignable")

    monkeypatch.setattr("orientai.rag.ingest.ingest_knowledge_base", fake_ingest)
    app.state.ingestion = IngestionManager(session_factory, settings)
    app.state.runtime = SimpleNamespace(store=None, embedder=None)
    response = await client.post("/api/v1/admin/ingestion", headers=admin)
    assert response.status_code == 202 and response.json()["status"] == "en_cours"
    await app.state.ingestion.wait()
    [run] = (await client.get("/api/v1/admin/runs", headers=admin)).json()
    assert run["status"] == "echec" and run["error"] == "Qdrant injoignable"
