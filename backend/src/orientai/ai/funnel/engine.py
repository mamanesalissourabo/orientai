"""Moteur de l'entonnoir : le LLM extrait les faits, le code décide de l'étape."""

from functools import lru_cache
from pathlib import Path

import yaml

from orientai.ai.funnel.models import (
    FunnelConfig,
    FunnelState,
    ProfileUpdate,
    StepConfig,
)

DEFAULT_CONFIG = Path(__file__).with_name("funnel.yaml")


class FunnelEngine:
    def __init__(self, config: FunnelConfig) -> None:
        if not config.steps:
            raise ValueError("L'entonnoir doit comporter au moins une étape")
        self.config = config

    @classmethod
    def from_yaml(cls, path: Path = DEFAULT_CONFIG) -> "FunnelEngine":
        return cls(FunnelConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))))

    def _is_complete(self, step: StepConfig, state: FunnelState) -> bool:
        if step.slots:
            return all(getattr(state.profile, slot) for slot in step.slots)
        return step.id in state.confirmed_steps

    def current_step(self, state: FunnelState) -> StepConfig:
        """Première étape non terminée (la dernière reste active une fois atteinte)."""
        for step in self.config.steps:
            if not self._is_complete(step, state):
                return step
        return self.config.steps[-1]

    def advance(
        self, state: FunnelState, update: ProfileUpdate, *, wants_next_step: bool
    ) -> FunnelState:
        """Intègre les nouvelles informations ; valide l'étape courante si demandé."""
        new_state = FunnelState(
            profile=state.profile.merge(update), confirmed_steps=list(state.confirmed_steps)
        )
        step = self.current_step(new_state)
        if wants_next_step and not step.slots and step.id not in new_state.confirmed_steps:
            new_state.confirmed_steps.append(step.id)
        return new_state

    def institutions_allowed(self, state: FunnelState) -> bool:
        """Les établissements ne sont cités qu'une fois la destination choisie."""
        return bool(state.profile.destination) or self.current_step(state).allow_institutions


@lru_cache
def get_funnel_engine() -> FunnelEngine:
    return FunnelEngine.from_yaml()
