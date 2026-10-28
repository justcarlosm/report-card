# DeepHaul CI gate — 2026-10-28 (B2: seed golden, advisory gate)

## Harvested run
- Repo: justcarlosm/deephaul, run_id 40771772348 (`trials/fixtures/deephaul-40771772348.log`)
- Harvester commit 86b7aa6: outcome signal derived from the stored tail
- Golden id: `deephaul-40771772348-ci-1` in `goldens/deephaul-seed.jsonl` (N=1, new file; existing seeds untouched)

## Breakage class
- `infra` — pytest step fails with 33 collection errors, each a pydantic
  ValidationError for Settings (DATABASE_URL and JWT_SECRET missing, no
  defaults; CI supplies no env). Missing CI env config, closest to infra —
  deliberately NOT `test-failure` (no assertion ran).

## Gate result (advisory)
- `evaluate` on the new golden: pass, reason `signal-match`
  (signal is a verbatim substring of the stored `log_tail`)
- Full gate replay over all goldens: 24 passed, 0 failed, failures []
- `goldens/sets.json`: `deephaul-40771772348-ci-1` mapped to `dev`

## Suite result
- `uv run --group dev pytest -q`: 74 passed, 1 skipped (green, includes gate test)

## eval-state entry
- Recorded via `state.record_run` (not hand-edited):
  `{passed: 24, failed: 0, failures: []}`, attribution `{'infra': 1}`
  (cumulative attribution now `{'verify': 3, 'infra': 1}`)

## Advisory note
- The gate is advisory: thresholds in `goldens/thresholds.json` stay
  provisional and were NOT touched. With N=1 in infra, no floors pinnable.
