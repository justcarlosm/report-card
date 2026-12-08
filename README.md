# Report Card (P12 Eval Platform)

Report Card is an evaluation harness that grades AI agent runs against golden trajectories. It replays recorded runs, checks each run against a rubric for correct outcome, required steps, and step budget, and tracks reliability and cost over repeated trials.

## Why it exists

Unit tests verify code, not agent behavior. An agent can pass every test and still fail the task: skipping steps, producing plausible but incomplete output, or succeeding once and failing the next run.

Without recorded expectations, every prompt or model change risks a silent regression. There is no cheap, repeatable way to tell whether the agent got better or worse.

Report Card solves this by recording golden trajectories (input, steps, outcome) and grading new runs against them. A deterministic rubric checks the outcome, the required steps, and the step budget. A model judge adds a second opinion for fuzzy output. Failures are attributed to the first wrong step, and reliability floors pin the expected pass rate per failure class, so regressions turn red before they ship.

## How to use

Prerequisites: Python 3.12+, `uv`, and a clone of this repo. No `.env` file, API keys, or path configuration are needed for grading. Keys are only required for the optional live judge in step 5.

1. Run the test suite to verify the install and the regression gate:

```bash
uv run --group dev pytest -q
```

The suite must be green. This includes the gate that fails on regressions in the golden trajectories.

2. Grade a single run against a rubric:

```python
from p12_eval.grade import grade_run

spec = {"required_kinds": ["classify", "locate", "verify"], "budget": 8}
result = grade_run(steps, spec, flipped=True)
# -> {"pass": True/False, "reason": ...}
```

`steps` is the list of step dicts from the run, each with a `kind`. `flipped` is True when the run reached the desired end state. The rubric fails the run on a missing flip, an error step, a missing required stage, or an over-budget step count.

3. Grade a trial round (multiple runs as one corpus):

```python
from p12_eval.trial import grade_round

summary = grade_round(runs, spec)
# -> {"n": ..., "by_verdict": {...}, "cost_per": {...}, "attribution": {...}}
```

Each run needs `steps`, `verdict`, and either an explicit `flipped` bool or a `world` before/after block. The summary counts outcomes, averages cost per outcome, and attributes each failure to its first wrong step.

4. Check reliability floors for repeated trials:

```python
from p12_eval.repeat import summarize, meets_floors

summary = summarize(trials, classes, k=3)
passes = meets_floors(summary, floors, k=3)
```

`trials` maps each task to its list of pass bools across repeats. `floors` comes from `goldens/thresholds.json`. New goldens land in dev by default and are promoted to test only when the gate is frozen for that class.

5. Optional: enable the live model judge for fuzzy output:

```bash
cp .env.example .env  # then fill in keys, never commit .env
```

```bash
P12_JUDGE_MODEL=<model-from-another-family> \
P12_JUDGE_API_KEY=<key> \
uv run --group dev pytest tests/test_judge_live.py -q
```

Without these variables the judge tests skip, and deterministic grading still works. Pass credentials inline per run, never commit them to `.env`.

The TypeSafe score variant uses the same pattern with `TYPESAFE_API_KEY` and `TYPESAFE_MODEL`.

## Layout

- `src/p12_eval/` — the library: run schema, golden loader, objective evaluator, rubric grader, end-state assertions (`world`), model judge (`judge`, plus the `judge_typesafe` variant), repeat-trial math (`repeat`), failure attribution (`attribute`), round summaries (`trial`), and trend history (`state`)
- `goldens/` — append-only golden trajectories, plus `sets.json` for the dev/test split and `thresholds.json` for per-class reliability floors
- `trials/` — trial corpora (JSONL run records), human labels, and agreement scripts
- `eval-state.json` — recorded run history (git-tracked)
- `docs/plans/` — the build plan; `HARVEST.md` explains how golden trajectories are collected

## Features
- Model judge as a second opinion, with agreement rate and Cohen's kappa against the deterministic grader (`judge`); live calls are env-gated via `P12_JUDGE_MODEL`
- Rubric grading for single runs, including a null-run check; end-state assertions for code and non-code tasks (`world`: equals/changed/unchanged/absent)
- First-wrong-step failure attribution, recorded in `eval-state.json`
- Repeat-trial reliability math: pass@k and pass^k per class (`repeat`), plus cost per passing run
- Dev/test split via `goldens/sets.json`; per-class reliability floors in `goldens/thresholds.json`

## Harness notes

- `goldens/` is append-only, so duplicate ids exist and the loader double-counts; consumers must dedupe last-wins.
- `Trajectory` retains the `world` field (`src/p12_eval/schema.py`).
