"""Moteur et sessions asynchrones, créés au premier besoin."""

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from orientai.core.config import get_settings
from orientai.core.errors import DatabaseNotConfiguredError


@lru_cache
def get_engine() -> AsyncEngine:
    url = get_settings().database_url
    if not url:
        raise DatabaseNotConfiguredError("DATABASE_URL n'est pas définie dans .env")
    return create_async_engine(url, pool_pre_ping=True)


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Fournit une session par requête ; rien n'est enregistré sans commit explicite."""
    async with get_sessionmaker()() as session:
        yield session
