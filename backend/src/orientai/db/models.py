"""Registre de tous les modèles : importé par Alembic et par les tests (create_all)."""

from orientai.domain.profiles.models import ParentProfile, SchoolResult, StudentProfile
from orientai.domain.users.models import RefreshToken, User, UserRole

__all__ = [
    "ParentProfile",
    "RefreshToken",
    "SchoolResult",
    "StudentProfile",
    "User",
    "UserRole",
]
