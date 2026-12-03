"""Primitives de sécurité : hachage des mots de passe, jetons d'accès et de rafraîchissement.

- Mots de passe : argon2id (paramètres par défaut d'argon2-cffi, recommandés par l'OWASP).
- Jeton d'accès : JWT signé, court (15 min), porté dans l'en-tête Authorization.
- Jeton de rafraîchissement : valeur aléatoire opaque, envoyée en cookie httpOnly ; seule
  son empreinte SHA-256 est stockée en base (une fuite de la base ne donne aucun jeton).
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from orientai.core.config import Settings
from orientai.core.errors import AuthenticationError

_hasher = PasswordHasher()
# Haché de référence : vérifié quand l'e-mail est inconnu, pour que le temps de réponse
# ne révèle pas l'existence d'un compte.
_DUMMY_HASH = _hasher.hash("mot-de-passe-factice")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_access_token(user_id: uuid.UUID, roles: list[str], settings: Settings) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "roles": roles,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.secret_key.get_secret_value(), settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> uuid.UUID:
    """Retourne l'identifiant de l'utilisateur ; lève AuthenticationError sinon."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "type"]},
        )
        if payload["type"] != "access":
            raise AuthenticationError("Jeton invalide")
        return uuid.UUID(payload["sub"])
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Session expirée") from exc
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise AuthenticationError("Jeton invalide") from exc


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
