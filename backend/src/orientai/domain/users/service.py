"""Cas d'usage : inscription, connexion, rafraîchissement et fermeture de session.

Le service porte les règles métier et la transaction (commit) ; il lève des erreurs
du domaine, traduites en HTTP par `core/errors.py`.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.core.config import Settings
from orientai.core.errors import AuthenticationError, ConflictError
from orientai.core.logging import get_logger
from orientai.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    password_needs_rehash,
    verify_password,
)
from orientai.domain.users.models import RefreshToken, User, UserRole
from orientai.domain.users.repository import RefreshTokenRepository, UserRepository
from orientai.domain.users.schemas import LoginRequest, RegisterRequest

logger = get_logger(__name__)

INVALID_CREDENTIALS = "E-mail ou mot de passe incorrect"


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    expires_in: int  # secondes
    refresh_token: str  # à placer dans un cookie httpOnly, jamais dans le corps
    refresh_expires_at: datetime


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._tokens = RefreshTokenRepository(session)

    async def register(self, data: RegisterRequest) -> User:
        if await self._users.get_by_email(data.email):
            raise ConflictError("Un compte existe déjà avec cet e-mail")
        user = User(
            email=data.email,
            password_hash=hash_password(data.password),
            full_name=data.full_name.strip(),
            role_links=[UserRole(role=data.role)],
        )
        self._users.add(user)
        try:
            await self._session.commit()
        except IntegrityError as exc:  # inscription simultanée avec le même e-mail
            await self._session.rollback()
            raise ConflictError("Un compte existe déjà avec cet e-mail") from exc
        logger.info("user.registered", user_id=str(user.id), role=data.role.value)
        return user

    async def login(self, data: LoginRequest) -> IssuedTokens:
        user = await self._users.get_by_email(data.email)
        # Vérification systématique (même sans compte) : temps de réponse constant.
        valid = verify_password(data.password, user.password_hash if user else None)
        if user is None or not valid or not user.is_active:
            raise AuthenticationError(INVALID_CREDENTIALS)
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(data.password)
        tokens = self._issue(user)
        await self._session.commit()
        logger.info("user.logged_in", user_id=str(user.id))
        return tokens

    async def refresh(self, refresh_token: str | None) -> IssuedTokens:
        """Échange un jeton de rafraîchissement contre une nouvelle paire (rotation)."""
        if not refresh_token:
            raise AuthenticationError("Session absente")
        stored = await self._tokens.get_by_hash(hash_token(refresh_token))
        now = datetime.now(UTC)
        if stored is None:
            raise AuthenticationError("Session invalide")
        if stored.revoked_at is not None:
            # Jeton déjà remplacé puis rejoué : probable vol, on ferme toutes les sessions.
            await self._tokens.revoke_all_for_user(stored.user_id, now)
            await self._session.commit()
            logger.warning("auth.refresh_token_reuse", user_id=str(stored.user_id))
            raise AuthenticationError("Session invalide")
        if stored.expires_at <= now or not stored.user.is_active:
            raise AuthenticationError("Session expirée")
        stored.revoked_at = now
        tokens = self._issue(stored.user)
        await self._session.commit()
        return tokens

    async def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        stored = await self._tokens.get_by_hash(hash_token(refresh_token))
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(UTC)
            await self._session.commit()

    async def authenticate(self, access_token: str) -> User:
        """Utilisateur correspondant à un jeton d'accès valide."""
        user = await self._users.get(decode_access_token(access_token, self._settings))
        if user is None or not user.is_active:
            raise AuthenticationError("Compte introuvable ou désactivé")
        return user

    def _issue(self, user: User) -> IssuedTokens:
        refresh = new_refresh_token()
        expires_at = datetime.now(UTC) + timedelta(days=self._settings.refresh_token_days)
        self._tokens.add(
            RefreshToken(
                id=uuid.uuid4(),
                user_id=user.id,
                token_hash=hash_token(refresh),
                expires_at=expires_at,
            )
        )
        return IssuedTokens(
            access_token=create_access_token(user.id, list(user.roles), self._settings),
            expires_in=self._settings.access_token_minutes * 60,
            refresh_token=refresh,
            refresh_expires_at=expires_at,
        )
