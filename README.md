# P12 Eval Platform (v1)
Golden trajectories, objective replay, regression gate, judge second column,
rubric grading, attribution counts, repeat-trial reliability, cost per flip,
dev/test split, per-class gates.

## Why it exists

Roadmap stage 10, the whole stage — the one real gap in the 2026-09-29
diagnostic. Agent loops outside code stall without a cheap reward function;
gbrain's 39k tests cover our code, not agent output quality. P12 is that
reward function: golden *trajectories* (not just correct answers),
LLM-as-judge calibration, prompt-diff regression gates. The build order is
deliberate: P4's CI logs seed the corpus (input → trajectory → outcome
triples with objective green/red), P2/P4/P5 trajectories are the graded
subjects, and the judge column extends grading to fuzzy output once
calibrated. Seed: ~30% (`testing` skill tiered runs, `test-state.json`
trend history).

## How to use

```bash
uv run --group dev pytest -q        # full suite incl. the gate, must be green
```

```python
from p12_eval.grade import grade_run

grade_run(steps, spec={"required_kinds": ["classify", "locate", "verify"], "budget": 8},
          flipped=True)
# -> {"pass": True/False, "reason": ...}

from p12_eval.trial import grade_round   # corpus-level: by_verdict, cost_per, attribution
from p12_eval.repeat import meets_floors  # per-class floor check (provisional thresholds)
```

Live judge calls are env-gated: set `P12_JUDGE_MODEL` to a model from a
different family than the agent under test, then
`uv run --group dev pytest tests/test_judge_live.py -q`. Without the key,
judge tests skip and code-correctness grading still works.

## Layout

- `src/p12_eval/` — `schema`, `loader`, `harvest`, `evaluate`, `grade`,
  `world` (end-state assertions), `judge` (+ `judge_typesafe`), `repeat`
  (pass@k/pass^k, cost per flip), `attribute` (first-wrong-step),
  `trial` (round grading), `state` (`eval-state.json` trend history)
- `goldens/` — append-only golden trajectories; `sets.json` (dev/test
  split), `thresholds.json` (per-class floors, provisional)
- `trials/` — trial corpora (`trial4-runs.jsonl`, `p4-v2-flip.jsonl`),
  human labels, agreement scripts, and the P5 desk runner
  (`trials/p5_desk_run.py`, see P5)
- `eval-state.json` — trend history (git-tracked)
- `docs/plans/2026-10-10-p12-v1.md` — v1 plan; `V1-GAPS.md` (G1–G8 closed),
  `HARVEST.md` (golden harvesting)

## Relation to siblings

P12 grades everyone: P2 trajectories (flip + citation gate), P4
trajectories (red-to-green flip or justified terminal state), P5 desk
output (human-agreement overlap). Direction is one-way: agents emit
trajectories, P12 scores them. The one exception is `trials/p5_desk_run.py`,
which lives here but executes P5's SPEC — it moves to P5 when the
LangGraph build lands.

## v1 shipped
- Judge second column with agreement + kappa (`src/p12_eval/judge.py`); model call env-gated via `P12_JUDGE_MODEL`
- Rubric grading (`grade.py`) + null-run; code and non-code end-state assertions (`world.py`: equals/changed/unchanged/absent)
- First-wrong-step attribution counts (`attribute.py`, recorded in `eval-state.json`)
- 3x replay round with pass@k / pass^k at k=1, provisional (`repeat.py`); k=3 floors await live P4 trial data
- Cost per flip by class (`repeat.cost_per_pass`)
- Dev/test split via `goldens/sets.json` (new goldens land in dev by default)
- Per-class floors in `goldens/thresholds.json` (provisional, k=1)

See `V1-GAPS.md` (all G1-G8 closed) and `docs/plans/2026-10-10-p12-v1.md`.

- `goldens/` — golden trajectory JSONL files (git-tracked, append-only)
- `src/p12_eval/` — schema, harvester, evaluator, gate
- `eval-state.json` — trend history (git-tracked)

## v0 done criteria
- [x] >=10 seed goldens from real hermes-agent CI failures, all green at harvest
- [x] `pytest tests/` fully green including the gate
- [x] Gate proven to catch a regression (mutation check, Task 8 step 3)
- [x] `eval-state.json` has at least one recorded run

## Trial round 1 numbers (2026-10-26, live P4, N=3)
- Corpus: `trials/trial4-runs.jsonl` (archived from scratch; see `trials/README.md`)
- by_verdict: fix-skipped=1 (ruff-F821-selfref), diagnosed=2 (lint, test-failure)
- attribution: `{verify: 3}` — no run reached verify; cost_per ~0.0s each
- Human labels (3 trial-4 + 2 P4 trajectories, `trials/human-labels-trial4.json`):
  code-vs-human agreement 0.2, Cohen's kappa 0.0. Code grader fails all 5
  (`no-flip`: nothing reached `fix-pr-drafted`); human passes 4/5 on
  justified-terminal-state grounds. They measure different things — recorded as fact.
- Judge status: env-gated (`P12_JUDGE_MODEL`), live call NOT yet exercised
  (no model credential in this env). Unblock: set `P12_JUDGE_MODEL` to a model
  from a different family than the agent and re-run
  `uv run --group dev pytest tests/test_judge_live.py -q`.
- Floors decision (Task 6, measured 2026-10-26): per-class trial N after
  last-wins dedupe is ruff-F821-selfref=1, lint=1, test-failure=1 —
  no class reaches the >=3 bar, and all 3 runs are skips
  (fix-skipped=1, diagnosed stops=2; attribution `{verify: 3}`, nothing
  reached verify). No floors pinnable: `goldens/thresholds.json` stays
  `{"unclassified": 0.95}` provisional, and `meets_floors` (shipped in
  `repeat.py`) stays unwired — pinning from all-skips would enshrine
  zero, and wiring without pinnable floors changes gate semantics for
  no gain.
- Provisional list: all three classes unpinned, judge live call
  unexercised, non-code goldens = 1.
  Next: P4 v2 flip, then re-trial to N>=3 per class.

## Flip calibration addendum (2026-10-26, P4 v2 first real flip)
- Corpus 5 -> 6: `trials/p4-v2-flip.jsonl` (2 runs, golden
  `hermes-agent-37856821721-ci-1`, frozen SHA
  `ca281b909151192bb77d4a932351307508c59d3b`, P4 commit
  `09650c8d8a47dc687a7b0cf2185f3a8520f9cea1`) + 1 label in
  `trials/human-labels-v2.json` (flip to verified green = pass,
  criterion justified-terminal-state, 6xquote: 2 runs x 3
  `method=quote` fixes, MAX_ITERATIONS=3 cap, verify green both cycles).
- Shipped `trial.grade_round` over the flip runs, spec
  `{required_kinds: [classify, locate, verify], budget: 8}` —
  printed output:
  `{"attribution": {}, "by_verdict": {"fix-pr-drafted": 2},
  "cost_per": {"fix-pr-drafted": 0.201}, "n": 2}`.
  Per-run shipped `grade_run`: both `flipped: True`, `rubric-pass`
  (8 steps each, all required kinds present, within budget).
- Code-vs-human over all 6 labeled samples via shipped
  `judge.agreement` / `judge.cohens_kappa` — printed outputs:
  agreement `0.3333333333333333`, kappa `0.07692307692307689`.
  Code `[F,F,F,F,F,T]`, human `[T,T,F,T,T,T]` (old 5 recomputed with
  shipped `grade_run`: all `no-flip` fails, as recorded above).
- Caveat: at N=6 this kappa is noise, not a result, and the model
  judge is still unexercised (no credential), so this is code-vs-human
  agreement only. Do not cite 0.077 as calibration.
- No threshold/gate change: 1 flip in 1 class does not meet N>=3 per
  class; floors decision stays with Task 5.

## Harness notes

- Run tests via `uv run --group dev pytest` (bare `pytest` lacks the module).
- `goldens/` is append-only, so duplicate ids exist and the loader double-counts; consumers must dedupe last-wins.
- `Trajectory` retains the `world` field (`src/p12_eval/schema.py`).
