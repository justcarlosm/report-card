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


def _t_steps(steps, outcome):
    return Trajectory(id="t2", input={}, steps=steps, outcome=outcome)


def test_evaluate_exit_code_signal_matches_nonzero():
    r = evaluate(_t({"verdict": "fail", "signal": "exit_code != 0"}))
    assert r == {"pass": True, "reason": "exit-nonzero-match"}


def test_evaluate_pass_verdict_green_when_clean():
    t = _t_steps(
        [{"kind": "ci_step", "name": "lint", "exit_code": 0, "log_tail": "ok"}],
        {"verdict": "pass"},
    )
    assert evaluate(t) == {"pass": True, "reason": "green"}


def test_evaluate_pass_verdict_still_failing_when_nonzero():
    t = _t_steps(
        [{"kind": "ci_step", "name": "lint", "exit_code": 1, "log_tail": "boom"}],
        {"verdict": "pass"},
    )
    assert evaluate(t) == {"pass": False, "reason": "still-failing"}


def test_evaluate_unknown_verdict():
    t = _t_steps([], {"verdict": "mystery"})
    assert evaluate(t) == {"pass": False, "reason": "unknown-verdict"}
