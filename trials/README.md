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
