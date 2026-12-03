"""Dépendances injectées dans les routes (alias `Annotated`).

Toute ressource partagée (settings, session, clients LLM/RAG…) passe par ici, ce
qui permet aux tests de la remplacer via `app.dependency_overrides`.
"""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.core.config import Settings, get_settings
from orientai.core.errors import AuthenticationError, PermissionDeniedError
from orientai.db.session import get_session
from orientai.domain.family import FamilyService
from orientai.domain.profiles import ProfileService
from orientai.domain.users import AuthService, Role, User

SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]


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
