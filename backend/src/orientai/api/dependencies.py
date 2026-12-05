"""Dépendances injectées dans les routes (alias `Annotated`).

Toute ressource partagée (settings, session, clients LLM/RAG…) passe par ici, ce
qui permet aux tests de la remplacer via `app.dependency_overrides`.
"""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orientai.ai.funnel import get_funnel_engine
from orientai.core.config import Settings, get_settings
from orientai.core.errors import (
    AuthenticationError,
    PermissionDeniedError,
    ServiceUnavailableError,
)
from orientai.db.session import get_session, get_sessionmaker
from orientai.domain.admin.service import AdminService, IngestionManager
from orientai.domain.catalog import CatalogService
from orientai.domain.conversations import ChatAgent, ConversationService
from orientai.domain.family import FamilyService
from orientai.domain.notifications import NotificationService
from orientai.domain.opportunities import OpportunityService
from orientai.domain.profiles import ProfileService
from orientai.domain.users import AuthService, Role, User

SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
# Pour les traitements qui durent plus que la requête (réponse diffusée en SSE).
SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)]


def get_auth_service(session: SessionDep, settings: SettingsDep) -> AuthService:
    return AuthService(session, settings)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    auth: AuthServiceDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise AuthenticationError("Authentification requise")
    return await auth.authenticate(credentials.credentials)


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def require_role(*roles: Role) -> Callable[[User], Awaitable[User]]:
    """Dépendance : l'utilisateur doit avoir au moins un des rôles indiqués."""

    async def _check(user: CurrentUserDep) -> User:
        if not any(user.has_role(role) for role in roles):
            raise PermissionDeniedError("Action réservée à un autre profil")
        return user

    return _check


AdminDep = Annotated[User, Depends(require_role(Role.ADMIN))]
StudentDep = Annotated[User, Depends(require_role(Role.BACHELIER))]
ParentDep = Annotated[User, Depends(require_role(Role.PARENT))]


def get_profile_service(session: SessionDep) -> ProfileService:
    return ProfileService(session)


ProfileServiceDep = Annotated[ProfileService, Depends(get_profile_service)]


def get_family_service(session: SessionDep) -> FamilyService:
    return FamilyService(session)


FamilyServiceDep = Annotated[FamilyService, Depends(get_family_service)]


def get_chat_agent(request: Request) -> ChatAgent:
    """Agent construit au démarrage (lifespan) ; remplacé par un faux agent dans les tests."""
    agent: ChatAgent | None = getattr(request.app.state, "agent", None)
    if agent is None:
        raise ServiceUnavailableError("L'assistant est momentanément indisponible")
    return agent


ChatAgentDep = Annotated[ChatAgent, Depends(get_chat_agent)]


def get_conversation_service(session: SessionDep, settings: SettingsDep) -> ConversationService:
    return ConversationService(
        session, get_funnel_engine(), history_turns=settings.llm_history_turns
    )


ConversationServiceDep = Annotated[ConversationService, Depends(get_conversation_service)]


def get_catalog_service(session: SessionDep, settings: SettingsDep) -> CatalogService:
    return CatalogService(session, stale_after_days=settings.catalog_stale_after_days)


CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]


def get_opportunity_service(session: SessionDep, settings: SettingsDep) -> OpportunityService:
    return OpportunityService(session, stale_after_days=settings.catalog_stale_after_days)


OpportunityServiceDep = Annotated[OpportunityService, Depends(get_opportunity_service)]


def get_notification_service(session: SessionDep) -> NotificationService:
    return NotificationService(session)


NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]


def get_admin_service(session: SessionDep, settings: SettingsDep) -> AdminService:
    return AdminService(session, settings)


AdminServiceDep = Annotated[AdminService, Depends(get_admin_service)]


def get_ingestion(request: Request) -> IngestionManager:
    manager: IngestionManager | None = getattr(request.app.state, "ingestion", None)
    if manager is None:
        raise ServiceUnavailableError("Ingestion indisponible sur ce serveur")
    return manager


IngestionDep = Annotated[IngestionManager, Depends(get_ingestion)]
