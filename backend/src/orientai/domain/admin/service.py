"""Cas d'usage du back-office : tableau de bord, imports des YAML, ingestion.

Les YAML de knowledge_base/ font foi : le back-office les lit, les importe et lance
l'indexation ; il ne modifie pas le contenu des fiches.
"""

import asyncio
import contextlib
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.core.config import Settings
from orientai.core.errors import ConflictError, OrientAIError, ServiceUnavailableError
from orientai.core.logging import get_logger
from orientai.domain.admin.freshness import (
    FreshnessScanner,
    dataset_files,
    files_hash,
)
from orientai.domain.admin.models import MaintenanceRun, RunKind, RunStatus
from orientai.domain.catalog import CatalogService
from orientai.domain.catalog import load_dataset as load_catalog
from orientai.domain.catalog.service import CatalogDatasetError
from orientai.domain.conversations.models import Conversation, Message
from orientai.domain.opportunities import OpportunityService
from orientai.domain.opportunities import load_dataset as load_opportunities
from orientai.domain.opportunities.models import SavedOpportunity
from orientai.domain.opportunities.service import OpportunityDatasetError
from orientai.domain.users.models import Role, User, UserRole
from orientai.rag.sources import METADATA_FILE, load_sources

logger = get_logger(__name__)


class DatasetError(OrientAIError):
    """Jeu de données invalide : rien n'a été importé."""

    status_code = 422
    code = "invalid_dataset"


def scanner(settings: Settings) -> FreshnessScanner:
    return FreshnessScanner(
        settings.knowledge_base_dir,
        settings.catalog_dataset_dir,
        settings.opportunities_dataset_dir,
        stale_after_days=settings.catalog_stale_after_days,
        warn_days=settings.freshness_warning_days,
    )


def kb_files(settings: Settings) -> list[Path]:
    """Fichiers indexés : metadata.yaml et les fichiers qu'il déclare."""
    kb = settings.knowledge_base_dir
    files = [kb / METADATA_FILE]
    with contextlib.suppress(OSError, ValueError):  # signalé par le rapport de fraîcheur
        files += [kb / s.file for s in load_sources(kb)]
    return [f for f in files if f.exists()]


def current_hash(kind: RunKind, settings: Settings) -> str:
    if kind is RunKind.CATALOGUE:
        return files_hash(dataset_files(settings.catalog_dataset_dir))
    if kind is RunKind.OPPORTUNITES:
        return files_hash(dataset_files(settings.opportunities_dataset_dir))
    return files_hash(kb_files(settings))


class AdminService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    # --- Journal ---------------------------------------------------------------

    async def last_runs(self) -> dict[RunKind, MaintenanceRun]:
        """Dernière opération de chaque type."""
        latest: dict[RunKind, MaintenanceRun] = {}
        for kind in RunKind:
            run = await self._session.scalar(
                select(MaintenanceRun)
                .where(MaintenanceRun.kind == kind)
                .order_by(MaintenanceRun.started_at.desc())
                .limit(1)
            )
            if run:
                latest[kind] = run
        return latest

    async def last_success_hash(self, kind: RunKind) -> str | None:
        return await self._session.scalar(
            select(MaintenanceRun.files_hash)
            .where(MaintenanceRun.kind == kind, MaintenanceRun.status == RunStatus.REUSSI)
            .order_by(MaintenanceRun.started_at.desc())
            .limit(1)
        )

    async def history(self, limit: int = 20) -> list[MaintenanceRun]:
        return list(
            await self._session.scalars(
                select(MaintenanceRun).order_by(MaintenanceRun.started_at.desc()).limit(limit)
            )
        )

    # --- Statistiques ----------------------------------------------------------

    async def stats(self) -> dict[str, int]:
        week_ago = datetime.now(UTC) - timedelta(days=7)
        rows = await self._session.execute(
            select(UserRole.role, func.count()).group_by(UserRole.role)
        )
        by_role: dict[Role, int] = {role: total for role, total in rows.all()}

        async def count(query: Any) -> int:
            return int(await self._session.scalar(query) or 0)

        return {
            "bacheliers": by_role.get(Role.BACHELIER, 0),
            "parents": by_role.get(Role.PARENT, 0),
            "nouveaux_comptes_7j": await count(
                select(func.count()).where(User.created_at >= week_ago)
            ),
            "conversations_7j": await count(
                select(func.count()).where(Conversation.updated_at >= week_ago)
            ),
            "messages_7j": await count(select(func.count()).where(Message.created_at >= week_ago)),
            "opportunites_suivies": await count(select(func.count()).select_from(SavedOpportunity)),
        }

    # --- Imports des YAML -------------------------------------------------------

    async def run_import(self, kind: RunKind, user_id: uuid.UUID | None = None) -> MaintenanceRun:
        """Importe le catalogue ou les opportunités ; journalise le résultat."""
        if kind is RunKind.INGESTION:
            raise ValueError("Utiliser IngestionManager pour l'ingestion")
        run = MaintenanceRun(  # inséré après l'import : started_at fixé dès maintenant
            kind=kind,
            triggered_by=user_id,
            files_hash=current_hash(kind, self._settings),
            started_at=datetime.now(UTC),
        )
        try:
            if kind is RunKind.CATALOGUE:
                catalog = load_catalog(self._settings.catalog_dataset_dir)
                summary: dict[str, Any] = asdict(
                    await CatalogService(self._session).import_dataset(catalog)
                )
            else:
                opportunities = load_opportunities(self._settings.opportunities_dataset_dir)
                summary = asdict(
                    await OpportunityService(self._session).import_dataset(opportunities)
                )
        except (ValidationError, CatalogDatasetError, OpportunityDatasetError, OSError) as exc:
            await self._session.rollback()
            run.status, run.error, run.finished_at = RunStatus.ECHEC, str(exc), datetime.now(UTC)
            self._session.add(run)
            await self._session.commit()
            raise DatasetError(f"Import refusé, rien n'a été modifié : {exc}") from exc
        run.status, run.summary, run.finished_at = RunStatus.REUSSI, summary, datetime.now(UTC)
        self._session.add(run)
        await self._session.commit()
        logger.info("admin.import", kind=kind.value, **summary)
        return run


# --- Ingestion en arrière-plan ---------------------------------------------------


@dataclass
class IngestionProgress:
    run_id: uuid.UUID
    embedded: int = 0
    total: int = 0


class IngestionManager:
    """Une ingestion à la fois, exécutée dans le processus de l'API.

    L'index n'est remplacé qu'à la fin (bascule d'alias Qdrant) : l'assistant continue
    de répondre avec l'ancien index pendant toute la durée.
    """

    def __init__(self, sessions: async_sessionmaker[AsyncSession], settings: Settings) -> None:
        self._sessions = sessions
        self._settings = settings
        self._task: asyncio.Task[None] | None = None
        self.progress: IngestionProgress | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self, runtime: Any, user_id: uuid.UUID | None) -> MaintenanceRun:
        if self.running:
            raise ConflictError("Une ingestion est déjà en cours")
        if runtime is None:
            raise ServiceUnavailableError("Ingestion indisponible : l'assistant IA est désactivé")
        async with self._sessions() as session:
            run = MaintenanceRun(
                kind=RunKind.INGESTION,
                triggered_by=user_id,
                files_hash=await asyncio.to_thread(current_hash, RunKind.INGESTION, self._settings),
            )
            session.add(run)
            await session.commit()
        self.progress = IngestionProgress(run.id)
        self._task = asyncio.create_task(self._run(run.id, runtime))
        return run

    def _on_progress(self, embedded: int, total: int) -> None:
        if self.progress:
            self.progress.embedded, self.progress.total = embedded, total

    async def _run(self, run_id: uuid.UUID, runtime: Any) -> None:
        from orientai.rag.ingest import ingest_knowledge_base

        status, summary, error = RunStatus.REUSSI, {}, None
        try:
            report = await ingest_knowledge_base(
                self._settings.knowledge_base_dir,
                runtime.store,
                runtime.embedder,
                chunk_size=self._settings.chunk_size,
                chunk_overlap=self._settings.chunk_overlap,
                on_progress=self._on_progress,
            )
            summary = asdict(report)
        except Exception as exc:  # journalisé et visible dans le back-office
            logger.exception("admin.ingestion_failed")
            status, error = RunStatus.ECHEC, str(exc) or exc.__class__.__name__
        async with self._sessions() as session:
            run = await session.get(MaintenanceRun, run_id)
            if run:
                run.status, run.summary, run.error = status, summary, error
                run.finished_at = datetime.now(UTC)
                await session.commit()
        self.progress = None

    async def close_interrupted(self) -> None:
        """Au démarrage : une ingestion « en cours » a été interrompue par l'arrêt du serveur."""
        async with self._sessions() as session:
            runs = await session.scalars(
                select(MaintenanceRun).where(MaintenanceRun.status == RunStatus.EN_COURS)
            )
            for run in runs:
                run.status, run.error = RunStatus.ECHEC, "Interrompue par un redémarrage du serveur"
                run.finished_at = datetime.now(UTC)
            await session.commit()

    async def wait(self) -> None:
        """Attend la fin de l'ingestion en cours (tests, arrêt propre)."""
        if self._task:
            await asyncio.gather(self._task, return_exceptions=True)

    async def cancel(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
