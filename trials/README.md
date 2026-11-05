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

## B3 — model judge wiring (choice CONFIRMED, live run blocked on credential)

- Wiring: `model_judge` in `src/p12_eval/judge.py` now POSTs to an
  OpenAI-compatible `/chat/completions` endpoint via stdlib only
  (`urllib`, `json`; zero runtime deps preserved). Env:
  `P12_JUDGE_MODEL` (required), `P12_JUDGE_API_KEY` (required for a
  live call), `P12_JUDGE_BASE_URL` (default
  `https://api.openai.com/v1`). Returns `{pass: bool, reason: str}`;
  any ambiguity (non-JSON, missing keys, HTTP error) raises
  `RuntimeError` — never fakes a verdict. Timeout 60s, no retries.
- Confirmed judge choice (2026-10-28, human-confirmed): `openai/gpt-6-luna`
  via OpenRouter (OpenAI-compatible endpoint), because (a) it is a
  different family from the rule-based P4 loop and from the
  Claude-family harness that authored the code grader, keeping the
  second column independent, (b) cheap structured-output pricing
  (~$0.10/$0.50 per 1M, human-verified on OpenRouter) fits
  per-trial judging, (c) OpenRouter is already the cost-tracking
  surface.
- CONFIRMED model id; credential supplied 2026-10-28.
  Live run (`tests/test_judge_live.py`, one real call on the first
  archived trial-4 run, shape-only asserts): PASS, real verdict
  `{'pass': False, 'reason': 'The required verify step is missing
  from the trajectory.'}.
- Agreement run 2026-10-28 (`trials/judge_agreement.py`, judge over all
  6 human-labeled samples, code labels from the recorded grader
  facts): model `[F,F,F,F,F,T]`, code `[F,F,F,F,F,T]`,
  human `[T,T,F,T,T,T]`. model-vs-code agreement 1.0, kappa 1.0;
  model-vs-human agreement 0.333, kappa 0.077 (== the recorded
  code-vs-human numbers, as expected when model == code).
- Finding: the wired judge reproduces the code grader exactly. It
  measures the same required-kinds/budget rubric, not the human
  justified-terminal-state criterion, so the second column is
  currently a duplicate of the first, not an independent signal.
  Calibration work (prompting the human criterion into the judge
  evidence) is open, not done here.
- Caveat: at N=6 this kappa is noise, not a result, same as the
  code-vs-human note above. The standard live command:

  `P12_JUDGE_MODEL=openai/gpt-6-luna P12_JUDGE_API_KEY=<key> P12_JUDGE_BASE_URL=https://openrouter.ai/api/v1 uv run --group dev pytest tests/test_judge_live.py -q`
- Jev score comparison 2026-10-28 (`trials/judge_agreement_typesafe.py`,
  model `jev-1.13.0` direct API, archived in
  `trials/jev-agreement-2026-10-28.json`): scores 0.94 / 0.96 / 0.23 /
  0.94 / 0.92 / 1.89 (confidence 0.66-0.94). At the >= 1.0
  threshold the bools are `[F,F,F,F,F,T]`, identical to Luna and code,
  so agreement/kappa match the Luna numbers exactly. The >= 1.0
  threshold hypothesis is refuted at bool level.
- But the continuous scores separate three clean groups: 0.23
  (human-fail), 0.92-0.96 (human-pass justified stops, high
  confidence), 1.89 (verified flip). The signal the bool rubric
  destroys survives in the score. Fitting a threshold between 0.23
  and 0.92 on N=6 would be overfitting; the next step is more
  samples, not a new cutoff.
- Judge decision 2026-10-28 (human-lean confirmed): Jev score is the
  judge direction, used as score-plus-confidence, never as a bool
  gate until a threshold pins on N>=3 per class (same discipline as
  floors). Luna stays wired as the cheap spare, not run by default.
  Rationale: Luna duplicates the code grader (zero information);
  Jev scores separate unsound / justified / verified with high
  confidence (signal worth calibrating).

## V2 — P2 corpora provenance (2026-11-04)

- `goldens/p2-questions.jsonl`: 3 fixed questions
  (`p2-q1-playwright-sandbox`, `p2-q2-ruff-f821`, `p2-q3-mcp-tools`),
  each `{id, question, spec, min_bar}` with P2 spec
  `required_kinds=[plan, retrieve, grade, synthesize]`, budget 8.
  `min_bar` is prose for the human labeler, not machine-checked.
- `p2-stub-baseline.jsonl` (n=3): `research(q, live=False)` stub runs
  archived as trial rows `{id: p2-stub-<qid>, verdict:
  report-emitted, flipped, steps, seconds: cost_seconds,
  breakage_class: research, provenance: {mode: stub}}`.
  Deterministic: collected twice, identical ignoring
  `cost_seconds`/`at`. Zero credits.
- `p2-live-round1.jsonl` (n=6): `research(q, live=True)` with
  `P2_SEARCH_PRIMARY=exa`, cache on. Ids `p2-live-<qid>-r1` (q1-q3
  capability) + `p2-live-<q1>-rep1..3` (q1 reliability repeats).
  Provenance mode `live` plus `search_primary` value. Cache-hit
  caveat: the 3 q1 reps ran at 0.017/0.009/0.007s (retrieval served
  from cache) — recorded honestly, not a real reliability signal.
- `p2-live-round1-fresh.jsonl` (n=3): q1 repeats with `P2_CACHE=0`
  (ids `p2-live-<q1>-fresh1..3`, 3.771/3.226/3.480s all >1s proving
  freshness). Honest reliability signal: 7-run q1 agreement (r1 + 3
  cache-hit reps + 3 fresh) unanimous flipped True.
- `human-labels-p2.json`: 12 draft labels (stub 3 + live 9), all
  `human_pass=true`, criterion `justified-terminal-state`, source
  `draft-unconfirmed` — awaiting Carlos confirmation, excluded from
  judge agreement until confirmed.

## V2 — selfref round provenance (2026-11-04)

- `p4-v2-selfref-round.jsonl` (6 rows = 3 trials x 2 cycles): P4 v2
  `triage(live=False)` on fresh disposable shallow checkouts at frozen
  SHA `ca281b9` (run 37856821721 golden tail c1, real ruff remainder
  c2), read-only default, no P4 commits. All 6 rows
  `fix-pr-drafted` flips, seconds 0.146-0.263, 6-line
  annotation-quote diffs, `ruff --select F821` green per trial.
- Floor math: class pool N=8 cycle-rows from 4 trial-units (6 new +
  2 pre-field `p4-v2-flip.jsonl` rows, which lack
  `seconds`/`breakage_class` and are attributed by golden id via
  `_is_selfref` fallback). flips=8, `pass_pow_3=1.0` via
  `repeat.summarize(k=3)` treating the selfref golden as one
  repeat-trial task; floor = 1.0-0.05 = 0.95 pinned in
  `thresholds.json` beside provisional `unclassified`.
- `tests/test_floors_live.py` wires `meets_floors` (True); gate glob
  narrowed to `goldens/*-seed` plus allowlist (`p2-questions.jsonl`)
  so the question-spec schema no longer trips the Trajectory gate.

## V2 — judge human-criterion experiment (2026-11-04, report only)

- `judge_human_criterion_2026-11-04.json` (N=6 confirmed labels:
  trial4x5 + v2x1; P2 drafts excluded). Criterion passed via
  `build_evidence` spec field only, no `src/` changes. Judge model
  `deepseek/deepseek-v4.1-flash-1017` (env; Luna not run this round).
- Outcome: model-vs-code agreement 1.0, kappa 1.0 (judge stayed
  duplicate of code); model-vs-human agreement 0.333, kappa 0.077
  (identical to the Oct 28 Luna numbers — the criterion spec field
  did not move the judge on these 6). Jev thresholds recomputed over
  archived scores (zero new credits): vs-human 1.0/0.333/0.333 at
  0.5/1.0/1.5 — Jev@0.5 matches human 6/6 but fitting a threshold on
  N=6 is overfitting. Nothing pinned.
- Confound note (`judge_model_note` field): baseline is
  Luna-without-criterion vs deepseek-with-criterion — model identity
  is confounded with the criterion condition. Open probe:
  Luna-with-criterion rerun.

## Follow-up — Luna-with-criterion rerun over 18 confirmed labels (2026-11-04)

- P2 verdict (Carlos 2026-11-04, ground truth, in `human-labels-p2.json`
  all `confirmed`): 3 stubs FAIL (internal corpus docs do not answer the
  questions; citations mechanical, fluent dead end), 9 live PASS (reports
  genuinely grounded on official docs).
- `judge_luna_criterion_2026-11-04.json` (N=18: 6 P4 + 12 P2; judge
  `openai/gpt-6-luna` via inline model override, `.env` untouched, no
  `src/` changes, 18/18 calls clean): overall vs-code 0.667/kappa 0.393,
  vs-human 0.500/kappa 0.110; P4 subset vs-code 1.0/1.0, vs-human
  0.333/0.077; P2 subset vs-code 0.500/0.0, vs-human 0.583/0.167.
- Square completion NO: Luna-with-criterion P4 bools identical to Oct 28
  Luna-without (`diverged: false`). Criterion prompting does not move the
  judge on the P4 subset (same null as deepseek-with-criterion).
- P2 judging is trail-only (rows carry no archived report text; P2 not
  re-run): 4 live passes failed on `report: null` alone, an artifact not a
  verdict. Report-archiving for future P2 collections is banked.
- Traceability note: the Oct 28 Luna-without-criterion bools live in this
  README's B3 prose, not a JSON artifact; archive them as JSON on the next
  agreement rerun. Nothing pinned; calibration open.
