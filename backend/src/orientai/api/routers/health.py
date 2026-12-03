"""Sondes de vie (liveness) et de disponibilité (readiness)."""

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from orientai import __version__
from orientai.api.dependencies import SessionDep, SettingsDep

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str


class ReadinessResponse(BaseModel):
    status: str
    database: str


@router.get("", response_model=HealthResponse)
async def liveness(settings: SettingsDep) -> HealthResponse:
    return HealthResponse(status="ok", version=__version__, environment=settings.app_env)


@router.get("/ready", response_model=ReadinessResponse)
async def readiness(session: SessionDep) -> ReadinessResponse:
    await session.execute(text("SELECT 1"))
    return ReadinessResponse(status="ok", database="ok")
