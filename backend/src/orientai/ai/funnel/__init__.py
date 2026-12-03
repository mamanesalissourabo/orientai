"""Entonnoir d'orientation guidé (profil -> filière -> … -> bourses), décrit en YAML."""

from orientai.ai.funnel.engine import FunnelEngine, get_funnel_engine
from orientai.ai.funnel.models import (
    FunnelConfig,
    FunnelState,
    ProfileUpdate,
    StepConfig,
    StepId,
    StudentProfile,
)

__all__ = [
    "FunnelConfig",
    "FunnelEngine",
    "FunnelState",
    "ProfileUpdate",
    "StepConfig",
    "StepId",
    "StudentProfile",
    "get_funnel_engine",
]
