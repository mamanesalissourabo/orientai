"""Module opportunités : bourses, concours, aides et suivi des candidatures."""

from orientai.domain.opportunities.models import (
    ApplicationStatus,
    Opportunity,
    OpportunityKind,
    SavedOpportunity,
)
from orientai.domain.opportunities.service import (
    ImportReport,
    OpportunityService,
    assess,
    load_dataset,
)

__all__ = [
    "ApplicationStatus",
    "ImportReport",
    "Opportunity",
    "OpportunityKind",
    "OpportunityService",
    "SavedOpportunity",
    "assess",
    "load_dataset",
]
