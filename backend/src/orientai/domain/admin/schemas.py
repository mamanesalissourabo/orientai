"""Contrats d'API du back-office."""

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from orientai.domain.admin.freshness import FreshnessStatus, ItemKind
from orientai.domain.admin.models import RunKind, RunStatus


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: RunKind
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    summary: dict[str, Any]
    error: str | None


class IngestionProgressRead(BaseModel):
    embedded: int
    total: int


class DatasetState(BaseModel):
    kind: RunKind
    last_run: RunRead | None
    # Fichiers modifiés depuis le dernier import (ou la dernière ingestion) réussi.
    changed: bool
    progress: IngestionProgressRead | None = None


class FreshnessCount(BaseModel):
    kind: ItemKind
    total: int
    a_verifier: int
    bientot: int


class Overview(BaseModel):
    stats: dict[str, int]
    datasets: list[DatasetState]
    freshness: list[FreshnessCount]
    stale_after_days: int
    errors: list[str]


class FreshnessItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: ItemKind
    key: str
    name: str
    verified_on: date
    age_days: int
    status: FreshnessStatus
    file: str
    url: str | None
