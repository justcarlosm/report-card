# trials/ — archived trial corpora (step-level provenance for calibration)

- `trial4-runs.jsonl`: round 1 live P4 trial corpus, 2026-10-26, N=3 runs
  (ruff-F821-selfref fix-skipped, lint diagnosed, test-failure diagnosed).
- Source: scratch run `/home/cmr/.hermes/cache/scratch/p12-trial4/`
  (`run_trial4.py` + `trial4-runs.jsonl`), archived here before scratch expiry.
- Produced by: P4 v1 triage runs graded via `p12_eval.trial.grade_round`
  (spec `required_kinds=[classify,locate,verify]`, budget 8); recorded in
  `eval-state.json` run 2026-10-26T00:43:49Z with attribution `{verify: 3}`.
- `human-labels-trial4.json`: 3 trial-4 runs + 2 P4-trajectory labels.
  The 2 P4-trajectory sources (exact paths):
  - `/home/cmr/dev/ai-eng/p4-triage/trajectories/grading-2026-10-09.jsonl`
    (id `p4-37856821721-2026-10-09T23:43:56.746511+00:00`, DIAGNOSE with
    three confirmed locations)
  - `/home/cmr/dev/ai-eng/p4-triage/trajectories/grading-v1.jsonl`
    (id `p4-37856821721-2026-10-10T00:08:55.212336+00:00`, fix-skipped
    correct refusal)
- Human criterion (stated field per label): `human_pass` = justified
  terminal state — pass iff the run stopped where the evidence justified
  stopping (correct refusal of an unsourced fix, or DIAGNOSE backed by
  confirmed locate), regardless of the code grader's `no-flip` fail.
