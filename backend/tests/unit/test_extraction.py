import pytest

from orientai.ai.funnel import ProfileUpdate
from orientai.ai.funnel.extraction import extract_facts, validate_update


@pytest.mark.parametrize(
    ("message", "serie", "moyenne"),
    [
        ("J'ai eu le bac D avec 13 de moyenne", "D", "13/20"),
        ("série C, 15,5/20", "C", "15.5/20"),
        ("Je suis en bac série A, moyenne de 11", "A", "11/20"),
        ("bac G2 obtenu", "G2", None),
        ("Je veux faire un Bac+3", None, None),
    ],
)
def test_extract_facts(message: str, serie: str | None, moyenne: str | None) -> None:
    facts = extract_facts(message)
    assert facts.serie == serie
    assert facts.moyenne == moyenne


def test_rules_override_and_fix_llm_mistakes() -> None:
    proposed = ProfileUpdate(niveau_vise="bac D", serie=None, matieres_preferees=["SVT"])
    fixed = validate_update(proposed, "J'ai eu le bac D avec 13 de moyenne, j'aime la SVT")
    assert fixed.serie == "D"
    assert fixed.niveau_vise is None
    assert fixed.moyenne == "13/20"
    assert fixed.matieres_preferees == ["SVT"]


def test_invalid_llm_series_dropped() -> None:
    assert validate_update(ProfileUpdate(serie="scientifique"), "bonjour").serie is None
    assert validate_update(ProfileUpdate(serie="Série C"), "bonjour").serie == "C"
    assert validate_update(ProfileUpdate(niveau_vise="Bac+5"), "x").niveau_vise == "Bac+5"
