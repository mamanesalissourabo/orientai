"""Entonnoir (transitions décidées par le code) et vérification des réponses."""

import pytest

from orientai.ai.funnel import FunnelEngine, FunnelState, ProfileUpdate, StudentProfile
from orientai.ai.prompts import get_prompt_library
from orientai.ai.verification import verify_answer


@pytest.fixture
def engine() -> FunnelEngine:
    return FunnelEngine.from_yaml()


def _advance(engine: FunnelEngine, state: FunnelState, nxt: bool = False, **kw: str) -> FunnelState:
    return engine.advance(state, ProfileUpdate(**kw), wants_next_step=nxt)


def test_funnel_walks_through_all_steps(engine: FunnelEngine) -> None:
    state = FunnelState()
    assert engine.current_step(state).id == "profil"
    state = _advance(engine, state, serie="D")
    assert engine.current_step(state).id == "filiere"
    state = _advance(engine, state, filiere="Médecine")
    assert engine.current_step(state).id == "formation"
    state = _advance(engine, state, type_formation="Faculté de santé")
    assert engine.current_step(state).id == "destination"
    assert not engine.institutions_allowed(state)
    state = _advance(engine, state, destination="Maroc")
    assert engine.current_step(state).id == "voies_acces"
    assert engine.institutions_allowed(state)
    state = _advance(engine, state, nxt=True)
    assert engine.current_step(state).id == "procedures"
    state = _advance(engine, state, nxt=True)
    state = _advance(engine, state, nxt=True)
    assert engine.current_step(state).id == "financement"  # dernière étape reste active


def test_next_step_request_cannot_skip_profile_slots(engine: FunnelEngine) -> None:
    state = _advance(engine, FunnelState(), nxt=True)
    assert engine.current_step(state).id == "profil"


def test_profile_merge_accumulates_lists_and_ignores_empty() -> None:
    profile = StudentProfile(serie="C", matieres_preferees=["maths"])
    merged = profile.merge(ProfileUpdate(matieres_preferees=["physique", "maths"], serie=""))
    assert merged.serie == "C"
    assert merged.matieres_preferees == ["maths", "physique"]


def test_system_prompt_contains_only_current_step(engine: FunnelEngine) -> None:
    state = FunnelState(profile=StudentProfile(serie="D"))
    prompt = get_prompt_library().render(
        "system",
        profile_summary=state.profile.summary(),
        step=engine.current_step(state),
        institutions_allowed=False,
        explicit_question=False,
    )
    assert "Choix de la filière" in prompt
    assert "Série du bac : D" in prompt
    assert "RÈGLE ABSOLUE" in prompt
    assert "Démarches" not in prompt


# --- Vérification ------------------------------------------------------------

TERMS = ["EMIG", "AMCI", "Campus France"]


def _verify(answer: str, **kw: object) -> list[str]:
    params: dict[str, object] = {
        "context": "Le budget à Rabat est de 4 000 – 5 500 MAD (Source : Numbeo, 2025-06).",
        "user_text": "",
        "has_passages": True,
        "institutions_allowed": True,
        "institution_terms": TERMS,
    } | kw
    report = verify_answer(answer, **params)  # type: ignore[arg-type]
    return [f"{i.kind}:{i.detail}" for i in report.issues]


def test_grounded_answer_passes() -> None:
    assert _verify("Compte entre 4000 et 5 500 MAD par mois (Source : Numbeo).") == []


def test_invented_amount_is_flagged() -> None:
    assert _verify("La bourse verse 150 000 FCFA (Source : ANAB).") == ["unsupported_number:150000"]


def test_small_numbers_are_ignored() -> None:
    assert _verify("Voici 3 pistes pour un Bac+5 (Source : Numbeo).") == []


def test_premature_institution_flagged_unless_named_by_student() -> None:
    assert _verify("Tu peux viser l'EMIG.", institutions_allowed=False, has_passages=False) == [
        "premature_institution:EMIG"
    ]
    assert (
        _verify(
            "L'EMIG est exigeante.",
            institutions_allowed=False,
            has_passages=False,
            user_text="Et l'EMIG ?",
        )
        == []
    )


def test_sourced_institution_accepted_for_explicit_question() -> None:
    answer = "L'AMCI accorde des bourses (Source : AMCI)."
    context = "La bourse AMCI concerne les étudiants nigériens."
    common = {"institutions_allowed": False, "context": context}
    assert _verify(answer, **common) == ["premature_institution:AMCI"]
    assert _verify(answer, **common, sourced_institutions_ok=True) == []
    # Un établissement absent des données reste signalé, même pour une question factuelle.
    assert _verify("Vise l'EMIG (Source : AMCI).", **common, sourced_institutions_ok=True) == [
        "premature_institution:EMIG"
    ]


def test_acronyms_are_case_sensitive() -> None:
    assert _verify("Une semaine d'emig…", institutions_allowed=False, has_passages=False) == []


def test_missing_citation_flagged() -> None:
    assert _verify("Le budget est raisonnable.") == ["missing_citation:aucune source citée"]
