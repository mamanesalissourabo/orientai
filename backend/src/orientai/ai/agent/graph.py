"""Graphe LangGraph de préparation d'un tour : « le LLM propose, le code valide ».

guard_input -> (hors périmètre ? compose) -> interpret -> route -> retrieve | tools -> compose

Le graphe prépare les messages envoyés au LLM ; la génération (diffusée en direct)
et la vérification sont faites ensuite par `OrientationAgent`.
"""

from dataclasses import dataclass
from typing import Literal, TypedDict, cast

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from orientai.ai.agent.schemas import Interpretation, TurnInput
from orientai.ai.funnel import FunnelEngine, FunnelState
from orientai.ai.funnel.extraction import validate_update
from orientai.ai.llm import ChatMessage, LLMClient, LLMOutputError
from orientai.ai.prompts import PromptLibrary
from orientai.ai.tools import CostOfLivingDataset, ExchangeRateService, ToolError, ToolResult
from orientai.core.logging import get_logger
from orientai.guardrails import Guardrails
from orientai.rag.retriever import Passage, Retriever

logger = get_logger(__name__)


class ProtectedPassage(Passage):
    protected_text: str


class TurnState(TypedDict, total=False):
    turn: TurnInput
    in_scope: bool
    interpretation: Interpretation
    funnel: FunnelState
    passages: list[ProtectedPassage]
    tools: list[ToolResult]
    messages: list[ChatMessage]


def is_explicit_question(state: TurnState) -> bool:
    """Question factuelle précise : les établissements des données sourcées peuvent être cités.

    L'anti-biais de l'entonnoir vise les recommandations spontanées ; il ne doit pas
    empêcher de répondre à « Comment marche la bourse AMCI ? ».
    """
    interpretation = state.get("interpretation")
    return interpretation is not None and interpretation.intent == "question_factuelle"


@dataclass
class AgentDeps:
    llm: LLMClient
    retriever: Retriever
    guardrails: Guardrails
    funnel: FunnelEngine
    prompts: PromptLibrary
    exchange_rates: ExchangeRateService
    cost_of_living: CostOfLivingDataset
    history_turns: int = 6


class TurnGraph:
    def __init__(self, deps: AgentDeps) -> None:
        self.deps = deps
        self.graph = self._build()

    # --- Nœuds ---------------------------------------------------------------

    async def guard_input(self, state: TurnState) -> TurnState:
        turn = state["turn"]
        scope = self.deps.guardrails.check_input(turn.message)
        logger.info(
            "agent.scope",
            in_scope=scope.in_scope,
            method=scope.method,
            query=self.deps.guardrails.safe_for_log(turn.message),
        )
        return {"in_scope": scope.in_scope, "funnel": turn.funnel}

    async def interpret(self, state: TurnState) -> TurnState:
        turn, funnel = state["turn"], state["funnel"]
        last_assistant = next(
            (m.content for m in reversed(turn.history) if m.role == "assistant"), ""
        )
        prompt = self.deps.prompts.render(
            "interpret",
            profile_summary=funnel.profile.summary(),
            step_title=self.deps.funnel.current_step(funnel).title,
            last_assistant_message=last_assistant[-1500:],
            message=turn.message,
        )
        try:
            interpretation = await self.deps.llm.complete_json(
                [ChatMessage(role="user", content=prompt)], Interpretation
            )
        except LLMOutputError:
            # Fail-open : on cherche dans la base avec le message brut.
            logger.warning("agent.interpret_fallback")
            interpretation = Interpretation(search_query=turn.message)
        update = validate_update(interpretation.profile_update, turn.message)
        new_funnel = self.deps.funnel.advance(
            funnel,
            update,
            wants_next_step=interpretation.wants_next_step,
        )
        logger.info(
            "agent.interpretation",
            intent=interpretation.intent,
            step=self.deps.funnel.current_step(new_funnel).id,
        )
        return {
            "interpretation": interpretation,
            "funnel": new_funnel,
            "in_scope": interpretation.intent != "hors_sujet",
        }

    async def retrieve(self, state: TurnState) -> TurnState:
        interpretation, turn = state["interpretation"], state["turn"]
        query = interpretation.search_query or turn.message
        passages = await self.deps.retriever.search(
            query, country=interpretation.country, doc_type=interpretation.doc_type
        )
        if not passages and (interpretation.country or interpretation.doc_type):
            passages = await self.deps.retriever.search(query)  # filtres trop stricts
        protected = self.deps.guardrails.protect_passages([p.text for p in passages])
        if protected.injection_detected:
            logger.warning("agent.injection_neutralized")
        return {
            "passages": [
                ProtectedPassage(**p.model_dump(), protected_text=text)
                for p, text in zip(passages, protected.texts, strict=True)
            ]
        }

    async def run_tools(self, state: TurnState) -> TurnState:
        interpretation = state["interpretation"]
        results: list[ToolResult] = []
        if interpretation.intent == "cout_de_la_vie" and interpretation.place:
            try:
                for entry in self.deps.cost_of_living.lookup(interpretation.place):
                    results.append(
                        ToolResult(
                            name="cout_de_la_vie",
                            content=entry.render(),
                            source=f"{entry.source} ({entry.date})",
                        )
                    )
            except ToolError as exc:
                results.append(
                    ToolResult(name="cout_de_la_vie", content=str(exc), source="", ok=False)
                )
        if interpretation.currency_from and interpretation.currency_to:
            try:
                rate = await self.deps.exchange_rates.get_rate(
                    interpretation.currency_from, interpretation.currency_to
                )
                results.append(
                    ToolResult(
                        name="taux_de_change",
                        content=rate.render(interpretation.amount),
                        source=f"{rate.source} ({rate.updated_at})",
                    )
                )
            except ToolError as exc:
                results.append(
                    ToolResult(name="taux_de_change", content=str(exc), source="", ok=False)
                )
        return {"tools": results}

    async def compose(self, state: TurnState) -> TurnState:
        turn, funnel = state["turn"], state["funnel"]
        step = self.deps.funnel.current_step(funnel)
        system = self.deps.prompts.render(
            "system",
            profile_summary=funnel.profile.summary(),
            step=step,
            institutions_allowed=self.deps.funnel.institutions_allowed(funnel),
            explicit_question=is_explicit_question(state),
        )
        if not state.get("in_scope", True):
            user = self.deps.prompts.render("off_topic", question=turn.message)
        else:
            user = self.deps.prompts.render(
                "context",
                passages=state.get("passages", []),
                tools=state.get("tools", []),
                question=turn.message,
            )
        history = turn.history[-2 * self.deps.history_turns :]
        return {
            "messages": [
                ChatMessage(role="system", content=system),
                *history,
                ChatMessage(role="user", content=user),
            ]
        }

    # --- Routage (décidé par le code) ---------------------------------------

    @staticmethod
    def after_guard(state: TurnState) -> Literal["interpret", "compose"]:
        return "interpret" if state["in_scope"] else "compose"

    @staticmethod
    def after_interpret(state: TurnState) -> Literal["retrieve", "run_tools", "compose"]:
        intent = state["interpretation"].intent
        if intent in ("taux_de_change", "cout_de_la_vie"):
            return "run_tools"
        if intent in ("salutation", "hors_sujet"):
            return "compose"
        return "retrieve"

    def _build(self) -> CompiledStateGraph:  # type: ignore[type-arg]
        builder = StateGraph(TurnState)
        builder.add_node("guard_input", self.guard_input)
        builder.add_node("interpret", self.interpret)
        builder.add_node("retrieve", self.retrieve)
        builder.add_node("run_tools", self.run_tools)
        builder.add_node("compose", self.compose)
        builder.add_edge(START, "guard_input")
        builder.add_conditional_edges("guard_input", self.after_guard)
        builder.add_conditional_edges("interpret", self.after_interpret)
        builder.add_edge("retrieve", "compose")
        builder.add_edge("run_tools", "compose")
        builder.add_edge("compose", END)
        return builder.compile()

    async def prepare(self, turn: TurnInput) -> TurnState:
        return cast(TurnState, await self.graph.ainvoke({"turn": turn}))
