# P12 Eval Platform (v0)
Golden trajectories, objective replay, regression gate. No judge yet.
- `goldens/` — golden trajectory JSONL files (git-tracked, append-only)
- `src/p12_eval/` — schema, harvester, evaluator, gate
- `eval-state.json` — trend history (git-tracked)

## v0 done criteria
- [x] >=10 seed goldens from real hermes-agent CI failures, all green at harvest
- [x] `pytest tests/` fully green including the gate
- [x] Gate proven to catch a regression (mutation check, Task 8 step 3)
- [x] `eval-state.json` has at least one recorded run
## Explicitly v1 (not here)
LLM-as-judge, trajectory-quality grading, prompt-diff attribution, dashboards.
