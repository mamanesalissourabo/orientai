"""Registre de tous les modèles : importé par Alembic et par les tests (create_all)."""

from orientai.domain.catalog.models import Institution, Program, Source
from orientai.domain.conversations.models import Conversation, Message
from orientai.domain.family.models import ParentStudentLink
from orientai.domain.profiles.models import ParentProfile, SchoolResult, StudentProfile
from orientai.domain.users.models import RefreshToken, User, UserRole

__all__ = [
    "Conversation",
    "Institution",
    "Message",
    "ParentProfile",
    "ParentStudentLink",
    "Program",
    "RefreshToken",
    "SchoolResult",
    "Source",
    "StudentProfile",
    "User",
    "UserRole",
]
