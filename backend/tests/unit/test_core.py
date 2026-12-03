from datetime import UTC, datetime, timedelta, timezone

import pytest
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient

from orientai.core.config import REPO_ROOT, Settings, resolve_path
from orientai.core.errors import NotFoundError
from orientai.db.base import UTCDateTime
from orientai.main import create_app


def test_relative_paths_resolve_from_repo_root() -> None:
    assert resolve_path("knowledge_base") == REPO_ROOT / "knowledge_base"
    assert (
        Settings(knowledge_base_path="knowledge_base").knowledge_base_dir.name == "knowledge_base"
    )


def test_utc_datetime_rejects_naive_dates() -> None:
    with pytest.raises(ValueError):
        UTCDateTime().process_bind_param(datetime(2026, 1, 1), dialect=None)  # type: ignore[arg-type]


def test_utc_datetime_converts_to_utc() -> None:
    niamey = timezone(timedelta(hours=1))
    stored = UTCDateTime().process_bind_param(datetime(2026, 1, 1, 12, tzinfo=niamey), dialect=None)  # type: ignore[arg-type]
    assert stored == datetime(2026, 1, 1, 11, tzinfo=UTC)


async def test_domain_errors_are_translated_to_http() -> None:
    app = create_app(Settings(app_env="test", log_level="WARNING"))
    router = APIRouter()

    @router.get("/boom")
    async def boom() -> None:
        raise NotFoundError("Formation introuvable")

    app.include_router(router)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.get("/boom")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Formation introuvable"}}
