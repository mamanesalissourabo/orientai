"""Exécution d'un tour : préparation (graphe), génération diffusée, vérification."""

from collections.abc import AsyncIterator

from orientai.ai.agent.graph import AgentDeps, TurnGraph, TurnState, is_explicit_question
from orientai.ai.agent.schemas import (
    AgentEvent,
    DoneEvent,
    Interpretation,
    SourceRef,
    SourcesEvent,
    StepEvent,
    TokenEvent,
    TurnInput,
    VerificationEvent,
)
from orientai.ai.verification import verify_answer
from orientai.core.logging import get_logger

logger = get_logger(__name__)


def _sources(state: TurnState) -> list[SourceRef]:
    refs: dict[str, SourceRef] = {}
    for passage in state.get("passages", []):
        refs.setdefault(
            passage.citation,
            SourceRef(
                label=passage.citation, kind="document", country=passage.country, file=passage.file
            ),
        )
    for tool in state.get("tools", []):
        if tool.ok and tool.source:
            refs.setdefault(tool.source, SourceRef(label=tool.source, kind="outil"))
    return list(refs.values())


class OrientationAgent:
    def __init__(self, deps: AgentDeps, *, temperature: float = 0.3) -> None:
        self._deps = deps
        self._graph = TurnGraph(deps)
        self._temperature = temperature

    async def run(self, turn: TurnInput) -> AsyncIterator[AgentEvent]:
        state = await self._graph.prepare(turn)
        funnel = state["funnel"]
        step = self._deps.funnel.current_step(funnel)
        yield StepEvent(step=step.id, title=step.title)

        sources = _sources(state)
        if sources:
            yield SourcesEvent(sources=sources)

        parts: list[str] = []
        async for chunk in self._deps.llm.stream(state["messages"], temperature=self._temperature):
            parts.append(chunk)
            yield TokenEvent(text=chunk)
        answer = "".join(parts).strip()

        in_scope = state.get("in_scope", True)
        if in_scope:
            context = "\n".join(
                [f"{p.citation}\n{p.text}" for p in state.get("passages", [])]
                + [f"{t.source}\n{t.content}" for t in state.get("tools", [])]
            )
            report = verify_answer(
                answer,
                context=context,
                user_text=turn.message + "\n" + funnel.profile.summary(),
                has_passages=bool(state.get("passages")),
                institutions_allowed=self._deps.funnel.institutions_allowed(funnel),
                institution_terms=self._deps.funnel.config.institution_terms,
                sourced_institutions_ok=is_explicit_question(state),
            )
            if not report.grounded:
                logger.warning("agent.unverified_answer", issues=[i.kind for i in report.issues])
            yield VerificationEvent(report=report)

        interpretation = state.get("interpretation") or Interpretation(intent="hors_sujet")
        yield DoneEvent(
            answer=answer, funnel=funnel, intent=interpretation.intent, in_scope=in_scope
        )
