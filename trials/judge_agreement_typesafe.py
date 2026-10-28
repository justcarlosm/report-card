"""One-off P12 experiment: run the TypeSafe score-primitive judge over every
human-labeled sample.

Mirrors trials/judge_agreement.py: same 6 labeled samples from the same 4
source files, same CODE_PASS facts. State is built from steps+outcome and
scored via judge_typesafe.score_trajectory; collects score/confidence/pass
per id. Prints a JSON summary (no secrets): per-id scores plus
agreement/kappa of the bool pass against code and human.

Run from the repo root with TYPESAFE_API_KEY and TYPESAFE_MODEL set;
prints JSON to stdout. Model id is argv[1] (overrides TYPESAFE_MODEL).
The model id is echoed in the output.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from p12_eval import judge, judge_typesafe  # noqa: E402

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
        os.environ["TYPESAFE_MODEL"] = sys.argv[1]
    model_id = os.environ.get("TYPESAFE_MODEL", "")
    labels = []
    for f in LABEL_FILES:
        with open(os.path.join(HERE, f), encoding="utf-8") as fh:
            labels.extend(json.load(fh))
    runs = load_runs()
    out = []
    for lab in labels:
        rid = lab["id"]
        run = runs[rid]
        state_text = json.dumps(
            {"steps": run.get("steps", []), "outcome": run.get("outcome", {})},
            sort_keys=True,
        )
        res = judge_typesafe.score_trajectory(state_text)
        out.append(
            {
                "id": rid,
                "score": res["score"],
                "confidence": res["confidence"],
                "model_pass": res["pass"],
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
                        "score": o["score"],
                        "confidence": o["confidence"],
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
