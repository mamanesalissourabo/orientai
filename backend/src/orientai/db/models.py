"""Registre de tous les modèles : importé par Alembic et par les tests (create_all)."""

from orientai.domain.admin.models import MaintenanceRun
from orientai.domain.catalog.models import Institution, Program, Source
from orientai.domain.conversations.models import Conversation, Message
from orientai.domain.family.models import ParentStudentLink
from orientai.domain.notifications.models import Notification
from orientai.domain.opportunities.models import Opportunity, SavedOpportunity
from orientai.domain.profiles.models import ParentProfile, SchoolResult, StudentProfile
from orientai.domain.users.models import RefreshToken, User, UserRole

__all__ = [
    "Conversation",
    "Institution",
    "MaintenanceRun",
    "Message",
    "Notification",
    "Opportunity",
    "ParentProfile",
    "ParentStudentLink",
    "Program",
    "RefreshToken",
    "SavedOpportunity",
    "SchoolResult",
    "Source",
    "StudentProfile",
    "User",
    "UserRole",
]
