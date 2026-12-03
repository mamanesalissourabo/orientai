"""Module famille : relation parent-bachelier."""

from orientai.domain.family.models import LinkStatus, ParentStudentLink
from orientai.domain.family.service import FamilyService

__all__ = ["FamilyService", "LinkStatus", "ParentStudentLink"]
