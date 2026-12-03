"""Dépendances injectées dans les routes (alias `Annotated`).

Toute ressource partagée (settings, session, clients LLM/RAG…) passe par ici, ce
qui permet aux tests de la remplacer via `app.dependency_overrides`.
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.core.config import Settings, get_settings
from orientai.db.session import get_session

SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
