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
