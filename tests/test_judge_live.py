"""Live judge test skeleton. Skips unless P12_JUDGE_MODEL is set.

The live call stays unexercised until a judge model from a different family
than the agent is configured; then set P12_JUDGE_MODEL and re-run this file.
"""

import json
import os

import pytest

from p12_eval import judge

MODEL = os.environ.get("P12_JUDGE_MODEL")

requires_judge_model = pytest.mark.skipif(
    not MODEL, reason="P12_JUDGE_MODEL not set; live judge call unexercised"
)


@requires_judge_model
def test_model_judge_returns_pass_and_reason():
    """One real call on the first archived trial-4 run; asserts shape only."""
    with open("trials/trial4-runs.jsonl", encoding="utf-8") as f:
        run = json.loads(f.readline())
    trail = json.dumps(run.get("steps", []))
    evidence = judge.build_evidence(
        trail=trail,
        state_diff=json.dumps(run.get("outcome", {}), sort_keys=True),
        spec={"required_kinds": ["classify", "locate", "verify"], "budget": 8},
    )
    out = judge.model_judge(evidence)
    assert isinstance(out["pass"], bool)
    assert isinstance(out["reason"], str) and out["reason"].strip()


def test_model_judge_env_gate_preserved():
    """Without P12_JUDGE_MODEL the call must raise, never silently fake."""
    if MODEL:
        pytest.skip("env is set; gate test only applies to the unset case")
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})
