"""Exceptions métier et leur traduction en réponses HTTP.

Les services lèvent des exceptions du domaine, jamais des HTTPException : la
traduction est centralisée ici. Une ressource hors du périmètre de l'utilisateur
donne 404 (et non 403) pour ne pas révéler son existence.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError


class OrientAIError(Exception):
    """Racine des erreurs de l'application."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "error"

    def __init__(self, message: str = "") -> None:
        super().__init__(message)
        self.message = message or self.__class__.__doc__ or self.code


class NotFoundError(OrientAIError):
    """Ressource introuvable."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(OrientAIError):
    """Conflit avec l'état actuel de la ressource."""

    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class AuthenticationError(OrientAIError):
    """Authentification requise ou invalide."""

    status_code = status.HTTP_401_UNAUTHORIZED
    code = "unauthenticated"


class PermissionDeniedError(OrientAIError):
    """Action non autorisée."""

    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


class ServiceUnavailableError(OrientAIError):
    """Dépendance externe indisponible (base, LLM, base vectorielle)."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "service_unavailable"


class DatabaseNotConfiguredError(ServiceUnavailableError):
    """DATABASE_URL n'est pas définie."""


def _error_body(code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message}}


async def _handle_domain_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, OrientAIError)
    return JSONResponse(status_code=exc.status_code, content=_error_body(exc.code, exc.message))


async def _handle_database_error(_: Request, exc: Exception) -> JSONResponse:
    # Ne jamais exposer la chaîne de connexion.
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=_error_body(
            "database_unavailable", f"Base de données indisponible ({type(exc).__name__})"
        ),
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(OrientAIError, _handle_domain_error)
    app.add_exception_handler(OperationalError, _handle_database_error)
