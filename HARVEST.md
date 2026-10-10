# HARVEST.md — Manual golden harvest procedure (v0)

Goldens are harvested manually with `gh`. No automation in v0 —
`src/p12_eval/harvest.py` only provides the `tail_lines` helper.

## Steps

1. List recent runs:
   ```
   gh run list --limit 20
   ```
2. Pick a run and inspect it:
   ```
   gh run view <RUN_ID> --log > /tmp/run.log
   ```
3. Keep the last 200 lines of the log for the golden step:
   ```python
   from p12_eval.harvest import tail_lines
   log_tail = tail_lines(open("/tmp/run.log").read(), 200)
   ```
4. Build a `Trajectory` (`src/p12_eval/schema.py`) with:
   - `steps` carrying the 200-line `log_tail`
   - `outcome` with the observed `verdict` and failure `signal`
   - `provenance` including the CI run ID, e.g. `{"gh_run_id": "<RUN_ID>"}`
5. Append the trajectory JSONL to `goldens/hermes-agent-seed.jsonl`:
   ```
   <trajectory-json> >> goldens/hermes-agent-seed.jsonl
   ```
6. Verify: `python3 -m pytest tests/ -v` stays green.

## Rules

- Tails are capped at 200 lines — never paste full logs into goldens.
- Every harvested golden records its `gh` run ID in `provenance`.
- `goldens/` is append-only; fix mistakes with a new line, not a rewrite.
- New goldens land in dev by default (`sets.json`); promote to test only when
  the gate is frozen for that breakage class.
- Required harvest fields: `breakage_class`, evidence via `evidence.collect`
  (SHA, read-only flag, grader version), seconds in `cost`.
- Non-code goldens carry end-state assertions (`world.check_end_state` kinds:
  equals/changed/unchanged/absent) instead of log-tail signals.
