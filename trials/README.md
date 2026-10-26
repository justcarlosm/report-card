# trials/ — archived trial corpora (step-level provenance for calibration)

- `trial4-runs.jsonl`: round 1 live P4 trial corpus, 2026-10-26, N=3 runs
  (ruff-F821-selfref fix-skipped, lint diagnosed, test-failure diagnosed).
- Source: scratch run `/home/cmr/.hermes/cache/scratch/p12-trial4/`
  (`run_trial4.py` + `trial4-runs.jsonl`), archived here before scratch expiry.
- Produced by: P4 v1 triage runs graded via `p12_eval.trial.grade_round`
  (spec `required_kinds=[classify,locate,verify]`, budget 8); recorded in
  `eval-state.json` run 2026-10-26T00:43:49Z with attribution `{verify: 3}`.
