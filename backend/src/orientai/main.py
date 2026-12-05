"""Point d'entrée de l'application FastAPI."""

import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from orientai import __version__
from orientai.api.routers import (
    admin,
    auth,
    catalog,
    chat,
    family,
    health,
    notifications,
    opportunities,
    profiles,
    users,
)
from orientai.core.config import Settings, get_settings
from orientai.core.errors import register_error_handlers
from orientai.core.logging import configure_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Construit les ressources partagées au démarrage et les libère à l'arrêt.

    L'agent IA (embeddings, Qdrant, client LLM) est construit une seule fois et exposé
    via `app.state.agent`, lu par `api/dependencies.get_chat_agent`.
    """
    settings: Settings = app.state.settings
    logger.info("startup", app=app.title, version=__version__)
    async with AsyncExitStack() as stack:
        if settings.agent_enabled:
            from orientai.ai.runtime import open_runtime  # import lourd : seulement si utile

            runtime = await stack.enter_async_context(open_runtime(settings))
            app.state.agent = runtime.agent
            app.state.runtime = runtime  # embeddings + index : ingestion lancée du back-office
            logger.info("agent.ready", model=settings.llm_model)
        if settings.database_url:
            from orientai.db.session import get_sessionmaker
            from orientai.domain.admin.service import IngestionManager

            ingestion = IngestionManager(get_sessionmaker(), settings)
            await ingestion.close_interrupted()
            app.state.ingestion = ingestion
            stack.push_async_callback(ingestion.cancel)
        if settings.scheduler_enabled:
            from orientai.db.session import get_sessionmaker
            from orientai.scheduler import build_scheduler

            scheduler = build_scheduler(settings, get_sessionmaker())
            scheduler.start()
            stack.callback(scheduler.shutdown, wait=False)
            logger.info("scheduler.started", jobs=[job.id for job in scheduler.get_jobs()])
        yield
    logger.info("shutdown")


async def _request_context(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Associe un identifiant à chaque requête et journalise sa durée."""
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=round((time.perf_counter() - started) * 1000, 1),
    )
    return response


def create_app(settings: Settings | None = None) -> FastAPI:
    """Crée l'application et enregistre middlewares, routes et gestionnaires d'erreurs."""
    settings = settings or get_settings()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(_request_context)
    register_error_handlers(app)

    for router_module in (
        health,
        auth,
        users,
        profiles,
        family,
        chat,
        catalog,
        opportunities,
        notifications,
        admin,
    ):
        app.include_router(router_module.router, prefix="/api/v1")
    return app


app = create_app()
