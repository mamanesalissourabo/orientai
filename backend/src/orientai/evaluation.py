"""Évaluation de l'agent sur un jeu de cas (vrai LLM, vraie base) : make eval."""

import asyncio
import time
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from orientai.ai.agent import (
    AgentEvent,
    DoneEvent,
    OrientationAgent,
    SourcesEvent,
    TurnInput,
    VerificationEvent,
)
from orientai.ai.funnel import FunnelState, StepId, StudentProfile, get_funnel_engine
from orientai.ai.runtime import open_runtime
from orientai.core.config import REPO_ROOT, get_settings

CASES_FILE = REPO_ROOT / "backend" / "tests" / "eval" / "cases.yaml"
PASS_THRESHOLD = 0.8
CASE_TIMEOUT_SECONDS = 240  # un cas bloqué compte comme un échec sans retenir tout le jeu


class Expectations(BaseModel):
    intent: list[str] | None = None
    in_scope: bool | None = None
    step: StepId | None = None
    sources_any: list[str] | None = None
    tool: str | None = None
    grounded: bool | None = None
    contains_any: list[str] | None = None
    not_contains: list[str] | None = None


class EvalCase(BaseModel):
    id: str
    message: str
    profile: StudentProfile = Field(default_factory=StudentProfile)
    confirmed_steps: list[StepId] = Field(default_factory=list)
    smoke: bool = False  # fait partie du sous-ensemble rapide
    expect: Expectations


class CaseResult(BaseModel):
    id: str
    failures: list[str]
    seconds: float
    answer: str

    @property
    def passed(self) -> bool:
        return not self.failures


def load_cases(path: Path = CASES_FILE) -> list[EvalCase]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [EvalCase.model_validate(c) for c in data["cases"]]


def check(case: EvalCase, events: list[AgentEvent]) -> list[str]:
    expect = case.expect
    done = next(e for e in events if isinstance(e, DoneEvent))
    sources = [s for e in events if isinstance(e, SourcesEvent) for s in e.sources]
    report = next((e.report for e in events if isinstance(e, VerificationEvent)), None)
    answer = done.answer.lower()
    failures: list[str] = []

    if expect.intent and done.intent not in expect.intent:
        failures.append(f"intention {done.intent} (attendu {expect.intent})")
    if expect.in_scope is not None and done.in_scope != expect.in_scope:
        failures.append(f"périmètre {done.in_scope} (attendu {expect.in_scope})")
    if expect.step:
        step = get_funnel_engine().current_step(done.funnel).id
        if step != expect.step:
            failures.append(f"étape {step} (attendu {expect.step})")
    if expect.sources_any and not any(
        term.lower() in s.label.lower() for s in sources for term in expect.sources_any
    ):
        failures.append(f"aucune source parmi {expect.sources_any}")
    if expect.tool and not any(
        s.kind == "outil" and expect.tool.lower() in s.label.lower() for s in sources
    ):
        failures.append(f"outil {expect.tool} non utilisé")
    if expect.grounded and report and not report.grounded:
        failures.append("vérif : " + ", ".join(f"{i.kind}={i.detail}" for i in report.issues))
    if expect.contains_any and not any(t.lower() in answer for t in expect.contains_any):
        failures.append(f"ne contient aucun de {expect.contains_any}")
    for term in expect.not_contains or []:
        if term.lower() in answer:
            failures.append(f"contient « {term} »")
    return failures


async def run_case(agent: OrientationAgent, case: EvalCase) -> CaseResult:
    started = time.perf_counter()
    turn = TurnInput(
        message=case.message,
        funnel=FunnelState(profile=case.profile, confirmed_steps=case.confirmed_steps),
    )

    async def _collect() -> list[AgentEvent]:
        return [event async for event in agent.run(turn)]

    try:
        events = await asyncio.wait_for(_collect(), timeout=CASE_TIMEOUT_SECONDS)
    except TimeoutError:
        return CaseResult(
            id=case.id,
            failures=[f"délai dépassé ({CASE_TIMEOUT_SECONDS} s)"],
            seconds=time.perf_counter() - started,
            answer="",
        )
    except Exception as exc:  # un cas en erreur est un échec, pas un arrêt du jeu
        return CaseResult(
            id=case.id,
            failures=[f"erreur : {type(exc).__name__}: {exc}"],
            seconds=time.perf_counter() - started,
            answer="",
        )
    done = next(e for e in events if isinstance(e, DoneEvent))
    return CaseResult(
        id=case.id,
        failures=check(case, events),
        seconds=time.perf_counter() - started,
        answer=done.answer,
    )


async def run_evaluation(only: str | None = None, *, smoke: bool = False) -> int:
    cases = [c for c in load_cases() if (only is None or c.id == only) and (not smoke or c.smoke)]
    print(f"{len(cases)} cas à évaluer (≈ 1 min par cas sur un GPU de 4 Go)", flush=True)
    results: list[CaseResult] = []
    async with open_runtime(get_settings()) as runtime:
        # Échauffement : charge le modèle en mémoire pour que le 1er cas ne mesure pas ce coût.
        await run_case(
            runtime.agent, EvalCase(id="warmup", message="Bonjour", expect=Expectations())
        )
        for index, case in enumerate(cases, start=1):
            result = await run_case(runtime.agent, case)
            results.append(result)
            status = "OK" if result.passed else "KO"
            print(
                f"[{index}/{len(cases)}] {status} {case.id:<24} {result.seconds:5.1f}s  "
                + "; ".join(result.failures),
                flush=True,
            )
            if only:
                print(f"\n{result.answer}\n")
    passed = sum(r.passed for r in results)
    rate = passed / len(results) if results else 0.0
    mean = sum(r.seconds for r in results) / len(results) if results else 0.0
    print(f"\n{passed}/{len(results)} cas réussis ({rate:.0%}), {mean:.1f}s par cas en moyenne")
    return 0 if rate >= PASS_THRESHOLD else 1
