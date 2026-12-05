"""Back-office (administrateurs) : fraîcheur des fiches, imports, ingestion."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from orientai.api.dependencies import AdminDep, AdminServiceDep, IngestionDep, SettingsDep
from orientai.domain.admin.freshness import FreshnessStatus, ItemKind, by_urgency
from orientai.domain.admin.models import RunKind
from orientai.domain.admin.schemas import (
    DatasetState,
    FreshnessCount,
    FreshnessItemRead,
    IngestionProgressRead,
    Overview,
    RunRead,
)
from orientai.domain.admin.service import current_hash, scanner

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
async def overview(
    request: Request, _: AdminDep, admin: AdminServiceDep, settings: SettingsDep
) -> Overview:
    ingestion = getattr(request.app.state, "ingestion", None)
    scan = await asyncio.to_thread(scanner(settings).scan)
    last = await admin.last_runs()
    datasets = []
    for kind in RunKind:
        reference = await admin.last_success_hash(kind)
        current = await asyncio.to_thread(current_hash, kind, settings)
        progress = ingestion.progress if ingestion and kind is RunKind.INGESTION else None
        datasets.append(
            DatasetState(
                kind=kind,
                last_run=RunRead.model_validate(last[kind]) if kind in last else None,
                changed=reference != current,
                progress=IngestionProgressRead(embedded=progress.embedded, total=progress.total)
                if progress
                else None,
            )
        )
    counts = [
        FreshnessCount(
            kind=kind,
            total=sum(1 for i in scan.items if i.kind is kind),
            a_verifier=sum(
                1 for i in scan.items if i.kind is kind and i.status is FreshnessStatus.A_VERIFIER
            ),
            bientot=sum(
                1 for i in scan.items if i.kind is kind and i.status is FreshnessStatus.BIENTOT
            ),
        )
        for kind in ItemKind
    ]
    return Overview(
        stats=await admin.stats(),
        datasets=datasets,
        freshness=counts,
        stale_after_days=settings.catalog_stale_after_days,
        errors=scan.errors,
    )


@router.get("/freshness")
async def freshness(
    _: AdminDep,
    settings: SettingsDep,
    kind: ItemKind | None = None,
    status_: Annotated[FreshnessStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[FreshnessItemRead]:
    scan = await asyncio.to_thread(scanner(settings).scan)
    items = [
        i
        for i in scan.items
        if (kind is None or i.kind is kind) and (status_ is None or i.status is status_)
    ]
    return [FreshnessItemRead.model_validate(i) for i in by_urgency(items)[:limit]]


@router.post("/imports/{kind}")
async def run_import(kind: RunKind, user: AdminDep, admin: AdminServiceDep) -> RunRead:
    if kind is RunKind.INGESTION:
        from orientai.core.errors import NotFoundError

        raise NotFoundError("Import inconnu")
    return RunRead.model_validate(await admin.run_import(kind, user.id))


@router.post("/ingestion", status_code=status.HTTP_202_ACCEPTED)
async def start_ingestion(request: Request, user: AdminDep, ingestion: IngestionDep) -> RunRead:
    runtime = getattr(request.app.state, "runtime", None)
    return RunRead.model_validate(await ingestion.start(runtime, user.id))


@router.get("/runs")
async def runs(
    _: AdminDep, admin: AdminServiceDep, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> list[RunRead]:
    return [RunRead.model_validate(r) for r in await admin.history(limit)]
