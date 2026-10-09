from p12_eval.evaluate import evaluate
from p12_eval.schema import Trajectory


def _t(outcome):
    return Trajectory(
        id="t1",
        input={},
        steps=[
            {
                "kind": "ci_step",
                "name": "lint",
                "exit_code": 1,
                "log_tail": "error: no-unused-vars at src/x.ts:12",
            }
        ],
        outcome=outcome,
    )


def test_evaluate_passes_on_matching_pattern():
    r = evaluate(_t({"verdict": "fail", "signal": "no-unused-vars"}))
    assert r["pass"] is True


def test_evaluate_fails_on_changed_signal():
    r = evaluate(_t({"verdict": "fail", "signal": "something-else-entirely"}))
    assert r["pass"] is False
    assert r["reason"] == "signal-mismatch"
