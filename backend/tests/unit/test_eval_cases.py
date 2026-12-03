from orientai.evaluation import load_cases


def test_eval_cases_are_valid_and_unique() -> None:
    cases = load_cases()
    assert len(cases) >= 25
    assert len({c.id for c in cases}) == len(cases)
