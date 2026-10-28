"""One-off B3 analysis: run the wired judge over every human-labeled sample.

Prints a JSON summary (no secrets): per-id model verdicts plus
agreement/kappa of model-vs-code and model-vs-human.
Code labels are the recorded facts from trials/README.md (code grader
fails all no-flip runs; the v2 flip run is rubric-pass).

Run from the repo root with judge env set; prints JSON to stdout.
Model id is argv[1] (overrides P12_JUDGE_MODEL); optional argv[2]
overrides P12_JUDGE_BASE_URL. The model id is echoed in the output.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from p12_eval import judge  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

LABEL_FILES = ["human-labels-trial4.json", "human-labels-v2.json"]
SOURCE_FILES = [
    "trial4-runs.jsonl",
    "p4-v2-flip.jsonl",
    os.path.join(
        os.path.expanduser("~"),
        "dev/ai-eng/p4-triage/trajectories/grading-2026-10-09.jsonl",
    ),
    os.path.join(
        os.path.expanduser("~"),
        "dev/ai-eng/p4-triage/trajectories/grading-v1.jsonl",
    ),
]

# Recorded code-grader verdicts (see trials/README.md): all no-flip
# samples fail; the v2 flip run passes.
CODE_PASS = {
    "p4-p12t4-selfref-2026-10-26T00:43:35.319936+00:00": False,
    "p4-p12t4-lint-2026-10-26T00:43:35.320248+00:00": False,
    "p4-p12t4-testfail-2026-10-26T00:43:35.320447+00:00": False,
    "p4-37856821721-2026-10-09T23:43:56.746511+00:00": False,
    "p4-37856821721-2026-10-10T00:08:55.212336+00:00": False,
    "p4-37856821721-2026-10-26T01:31:05.286679+00:00": True,
}

SPEC = {"required_kinds": ["classify", "locate", "verify"], "budget": 8}


def load_runs():
    runs = {}
    for f in SOURCE_FILES:
        path = f if os.path.isabs(f) else os.path.join(HERE, f)
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    r = json.loads(line)
                    runs[r["id"]] = r
    return runs


def main():
    if len(sys.argv) > 1:
        os.environ["P12_JUDGE_MODEL"] = sys.argv[1]
    if len(sys.argv) > 2:
        os.environ["P12_JUDGE_BASE_URL"] = sys.argv[2]
    model_id = os.environ.get("P12_JUDGE_MODEL", "")
    labels = []
    for f in LABEL_FILES:
        with open(os.path.join(HERE, f), encoding="utf-8") as fh:
            labels.extend(json.load(fh))
    runs = load_runs()
    out = []
    for lab in labels:
        rid = lab["id"]
        run = runs[rid]
        ev = judge.build_evidence(
            trail=json.dumps(run.get("steps", [])),
            state_diff=json.dumps(run.get("outcome", {}), sort_keys=True),
            spec=SPEC,
        )
        res = judge.model_judge(ev)
        out.append(
            {
                "id": rid,
                "model_pass": res["pass"],
                "reason": res["reason"],
                "human_pass": lab["human_pass"],
                "code_pass": CODE_PASS[rid],
            }
        )
    model = [o["model_pass"] for o in out]
    code = [o["code_pass"] for o in out]
    human = [o["human_pass"] for o in out]
    print(
        json.dumps(
            {
                "judge_model": model_id,
                "n": len(out),
                "samples": [
                    {
                        "id": o["id"],
                        "model": o["model_pass"],
                        "code": o["code_pass"],
                        "human": o["human_pass"],
                    }
                    for o in out
                ],
                "model_vs_code": {
                    "agreement": judge.agreement(code, model),
                    "kappa": judge.cohens_kappa(code, model),
                },
                "model_vs_human": {
                    "agreement": judge.agreement(human, model),
                    "kappa": judge.cohens_kappa(human, model),
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
