"""Contrats de l'agent : interprétation du message (JSON contraint) et événements émis."""

from typing import Literal

from pydantic import BaseModel, Field

from orientai.ai.funnel import FunnelState, ProfileUpdate, StepId
from orientai.ai.llm import ChatMessage
from orientai.ai.verification import VerificationReport

Intent = Literal[
    "orientation",
    "question_factuelle",
    "taux_de_change",
    "cout_de_la_vie",
    "salutation",
    "hors_sujet",
]
DocType = Literal["bourse", "université", "procédure", "témoignage"]


class Interpretation(BaseModel):
    """Ce que le LLM propose ; le code valide et décide (route, étape, filtres)."""

    intent: Intent = "orientation"
    search_query: str = ""
    country: str | None = None
    doc_type: DocType | None = None
    amount: float | None = None
    currency_from: str | None = None
    currency_to: str | None = None
    place: str | None = None
    profile_update: ProfileUpdate = Field(default_factory=ProfileUpdate)
    wants_next_step: bool = False


class TurnInput(BaseModel):
    """Un tour de conversation : message, historique récent et état du parcours."""

    message: str
    history: list[ChatMessage] = Field(default_factory=list)
    funnel: FunnelState = Field(default_factory=FunnelState)


class SourceRef(BaseModel):
    label: str
    kind: Literal["document", "outil"]
    country: str | None = None
    file: str | None = None


# --- Événements diffusés au client (SSE en phase 2) --------------------------


class StepEvent(BaseModel):
    type: Literal["step"] = "step"
    step: StepId
    title: str


class SourcesEvent(BaseModel):
    type: Literal["sources"] = "sources"
    sources: list[SourceRef]


class TokenEvent(BaseModel):
    type: Literal["token"] = "token"
    text: str


class VerificationEvent(BaseModel):
    type: Literal["verification"] = "verification"
    report: VerificationReport


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"
    answer: str
    funnel: FunnelState
    intent: Intent
    in_scope: bool


AgentEvent = StepEvent | SourcesEvent | TokenEvent | VerificationEvent | DoneEvent
