# P12 Eval Platform (v1)
Golden trajectories, objective replay, regression gate, judge second column,
rubric grading, attribution counts, repeat-trial reliability, cost per flip,
dev/test split, per-class gates.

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
