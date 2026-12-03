"""Module profils : bachelier et parent."""

from orientai.domain.profiles.models import (
    Aisance,
    LienParental,
    ParentProfile,
    SchoolResult,
    StudentProfile,
)
from orientai.domain.profiles.service import ProfileService, to_funnel_profile

__all__ = [
    "Aisance",
    "LienParental",
    "ParentProfile",
    "ProfileService",
    "SchoolResult",
    "StudentProfile",
    "to_funnel_profile",
]
