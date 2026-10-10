import pytest

from p12_eval import judge


def test_agreement_and_kappa():
    code = [True, True, False, False, True, False]
    model = [True, False, False, False, True, True]
    assert judge.agreement(code, model) == pytest.approx(4 / 6)
    k = judge.cohens_kappa(code, model)
    assert -1.0 <= k <= 1.0


def test_perfect_agreement_kappa_is_one():
    assert judge.cohens_kappa([True, False], [True, False]) == pytest.approx(1.0)


def test_judge_evidence_requires_state_diff():
    with pytest.raises(ValueError):
        judge.build_evidence(trail="...", state_diff=None, spec=None)
