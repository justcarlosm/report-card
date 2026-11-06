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

## Evidence round — round-2 provenance (2026-11-04)

- `p2-live-round2.jsonl` (n=6 rows): same 3 questions with exact
  text/ids from `goldens/p2-questions.jsonl` (q1 capability +
  q1x3 reliability repeats + q2/q3 capability), `research(q,
  live=True)` with `P2_SEARCH_PRIMARY=exa`, `P2_CACHE=0`
  throughout. Ids `p2-r2-<qid>-r1`, q1 extras
  `p2-r2-<q1id>-fresh1..3`. Provenance
  `{mode: live-fresh-cacheoff, search_primary: exa, at: iso}`.
- Freshness timings (all >1s, none flagged): q1-r1 12.625s, q2-r1
  10.669s, q3-r1 10.436s, q1-fresh1 7.053s, q1-fresh2 7.141s,
  q1-fresh3 5.634s. Grade: n=6, by_verdict `{report-emitted: 6}`,
  cost_per 8.93s, attribution `{}`, 6/6 rubric-pass. Report
  lengths 4689-4859 chars/row, every row >= 200 asserted pre-write.
- Byte-identical q1 repeats note: the 4 q1 reports are 4689 chars
  each, byte-identical text (deterministic synthesis from the same
  retrieved docs across fresh runs) — recorded honestly, not a
  cache leak (seconds prove fresh retrieval each time).
- Labels: 6 round-2 rows confirmed PASS per Carlos 2026-11-04
  (criterion `justified-terminal-state`); 12 older labels
  byte-untouched.

## Evidence round — Luna-with-reports (2026-11-04, report only)

- `judge_luna_round2_2026-11-04.json` (N=6 confirmed labels, judge
  `openai/gpt-6-luna` via inline override, `.env` untouched, no
  `src/` changes, 6 live calls, 0 judge-errors).
- Evidence per row: trail (steps JSON) + state_diff (JSON of
  `{verdict, flipped, report}` WITH full report text) + spec (row
  question spec + human_criterion field, same P2 wording as the V2
  rerun).
- Outcome: model-vs-code 0.0/kappa 0.0, model-vs-human 0.0/kappa
  0.0 — Luna failed all 6 rows on substantive verified-real
  grounds: q1 rows (no synthesized None-vs-False answer,
  conflicting default claims unadjudicated), q2 (evidence list
  without explaining F821 or its fix), q3 (evidence list without
  explaining MCP tool exposure). Zero `report:null` reasons.
- Needle check vs V2 trail-only P2 subset (n=12, same 3 questions,
  different runs): NO — report-null artifact fails 4/9 human-pass
  rows -> 0/6 (eliminated by construction), but human-pass fail
  rate went 4/9 -> 6/6. Explicit non-conclusion at N=6; pin
  nothing.

## Evidence round — Jev-with-reports (2026-11-04, report only)

- `judge_typesafe_round2_2026-11-04.json` (model `jev-1.13.0`,
  same as Oct 28 so scores comparable, 6 live calls, 0 errors).
  state_text = JSON of `{steps, outcome-ish {verdict, flipped},
  report}` WITH report text (differs from the Oct 28 steps+outcome
  shape).
- Per-row scores: q1-r1 0.57, q2-r1 0.34, q3-r1 0.29, q1-fresh1
  0.62, q1-fresh2 0.62, q1-fresh3 0.63 (conf 0.32-0.58).
- Round-2 thresholds: @0.5 vs-human 4/6, vs-code 4/6; @1.0 0/6
  both; @1.5 0/6 both (kappa degenerate, all-pass reference
  columns). Oct 28 P4 table restated (archived, zero new calls):
  @0.5 vs-human 6/6 vs-code 2/6; @1.0/@1.5 vs-human 2/6 vs-code
  6/6.
- Overfitting warning: fitting a threshold on N=6 would be
  overfitting; pin nothing.

## Evidence round — final ruling (Carlos 2026-11-04)

- STAND BY ALL 6 PASSES. Both judges' fails on round-2 stand
  recorded as threshold disagreement with human ground truth, not
  as ground-truth change. q1 has Jev corroborating the human pass;
  q2/q3 have both judges failing and the human passing anyway.
- Soften the V2-commit overclaim: write "zero contradictions
  flagged/adjudicated" (the q1 report contains a surface
  default-value conflict, issue 2273 vs API docs, unadjudicated),
  not "zero contradictions anywhere".
- Named open spec question for future rounds (not resolved here):
  the spec field never states whether good sources rescue co-cited
  junk or whether evidence-lists without synthesis prose can pass.
- Three-reader slate on round-2 (N=6 rows): human 6/6 pass, Sonia
  0/6, Jev@0.5 4/6.

## Follow-up — Sonia-with-criterion rerun over 18 confirmed labels (2026-11-04)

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

## Cite-filter — round-3 provenance (2026-11-04)

- `p2-live-round3.jsonl` (n=6 rows): same 3 questions with exact
  text/ids from `goldens/p2-questions.jsonl` (q1 capability +
  q1x3 reliability repeats + q2/q3 capability), `research(q,
  live=True)` with `P2_SEARCH_PRIMARY=exa`, `P2_CACHE=0`
  throughout, pipeline `cite-filter-v1` (P2 `MIN_CITE_SCORE=1`,
  citations-only flip). Ids `p2-r3-<qid>-r1`, q1 extras
  `p2-r3-<q1id>-fresh1..3`. Provenance
  `{mode: live-fresh-cacheoff, pipeline: cite-filter-v1,
  search_primary: exa}`.
- Freshness timings (all >1s, none flagged): q1-r1 6.879s, q2-r1
  7.551s, q3-r1 4.934s, q1-fresh1 4.517s, q1-fresh2 6.005s,
  q1-fresh3 6.531s. Grade: n=6, by_verdict `{report-emitted: 6}`,
  cost_per 6.07s, attribution `{}`, 6/6 rubric-pass. Report
  lengths 4241-4827 chars/row, every row >= 200 asserted pre-write.
- Byte-identical q1 repeats note: the 4 q1 reports are 4510 chars
  each, byte-identical text (deterministic synthesis from the same
  retrieved docs across fresh runs) — recorded honestly, not a
  cache leak (seconds prove fresh retrieval each time).
- Junk-count comparison (from archives, independently verified):
  round-2 total 10 vs round-3 total 0; honest-consequence rows none.
- Labels: 6 round-3 rows CONFIRMED PASS per Carlos 2026-11-04
  ruling (as drafted, reasons unchanged); 18 older labels
  byte-untouched.

## Synthesis round — frozen fixtures + replay determinism (2026-11-05)

- `fixtures/frozen-docs-q1.json`, `-q2.json`, `-q3.json`: 12 full
  doc dicts each (as retrieved, byte-archived with query lists +
  capture timestamps). Queries per fixture are `[question] +
  hops[:max_hops-1]` built via the public p2 `intake` → `plan_hops`
  → `retrieve(q, live=True)` path (never a reimplementation):
  q1 `[question]+in+playwright-python`, q2 `[question]+ruff+rule`,
  q3 `[question]+model+context`. Capture ran from p2-research with
  `P2_SEARCH_PRIMARY=exa`; 9 retrieval sequences total (cap 12).
- `trials/replay_p2.py` (durable harness, committed): loads a
  fixture, runs grade→detect→synthesize over the archived docs,
  emits a trial row with retrieve steps flagged `frozen: true`,
  full report, and provenance `{mode: frozen-replay, fixture,
  pipeline: template|synth-v1}`. Imports p2 from
  `/home/cmr/dev/ai-eng/p2-research/src` via documented `sys.path`
  insert (absolute path — banked hardening item: move to
  env-var-with-fallback, owner p12, not done here). Grading lives
  in tests/consumers, not the harness.
- `tests/test_frozen_replay.py`: determinism proof — replays the
  q1 fixture twice in-process, rows identical ignoring
  seconds/at. q1-only coverage is a known gap (banked hardening
  item: parametrize over q2/q3, owner p12, not done here).

## Synthesis round — A/B replay + grading + drafts (2026-11-05)

- `p2-frozen-baseline.jsonl` (n=3, ids `p2-fb-<qid>`, provenance
  pipeline `template`): replayed BEFORE the p2 v1 change landed,
  so baseline rows are genuine template code. Per-row seconds
  0.005/0.002/0.002; all 9 retrieve steps `frozen: true`;
  zero live calls. `grade_round` P2 spec n=3, by_verdict
  `{report-emitted: 3}`, attribution `{}` (all rubric-pass).
- `p2-frozen-v1.jsonl` (n=3, ids `p2-v1-<qid>`, pipeline
  `synth-v1`, p2 v1 code `3a84512`): same fixtures, Answer
  present. Per-row seconds 0.006/0.002/0.002. `grade_round` n=3,
  by_verdict `{report-emitted: 3}`, attribution `{}` (all
  rubric-pass). Baseline file untouched.
- A/B comparison (baseline vs v1, identical frozen docs, computed
  from archives): junk-cited 0 both corpora (q1 11 cited / 1
  zero-score kept in Evidence; q2 9 cited / 3 zero-score excluded;
  q3 12 cited / 0 zeros); Answer absent baseline, present v1 (3
  bullets each, excerpts q1 495/477/496, q2 499/411/494, q3
  496/496/490, all <=500); Open conflicts `none detected` all 3
  v1 rows (`detect()` fired zero contradict steps); flipped True
  all 6 rows (verdict `report-emitted`); report-length deltas
  q1 +1799 (4685->6484), q2 +1741 (4241->5982), q3 +1888
  (4667->6555).
- Drafts (strict first human read of the v1 Answers,
  `draft-unconfirmed`): `p2-v1-q1` PASS (excerpts cover both
  halves — issue 2273 None-vs-default, API Defaults to false,
  Docker root-user guidance); `p2-v1-q2` FAIL (Answer never states
  what F821 detects nor any resolution; F821+TC004 excerpts are
  page-chrome boilerplate, third is marketing copy);
  `p2-v1-q3` PASS borderline (MCP definition, server-capabilities
  sentence, tools-exposed-to-models line land within cap).

## Synthesis round — ruling + Luna re-read (2026-11-05)

- Final ruling (Carlos 2026-11-05, authoritative): all 3 v1 drafts
  CONFIRMED as drafted (q1 PASS, q2 FAIL, q3 PASS borderline).
  `human-labels-p2.json` now 27 total; the 3 v1 rows went
  `draft-unconfirmed` → `confirmed` with human_pass/reasons
  byte-identical, 24 older labels byte-untouched.
- `judge_luna_v1_2026-11-05.json` (first wave, retained
  unmodified): N=3, 3 live calls + 1 retry each, 0 judged / 3
  judge-errors — a transient provider-side burst (auth, routing,
  credits, and model all verified healthy post-wave; live probe
  OK). Pairs n/a; moved-needle unobservable; explicit
  non-conclusion.
- `judge_luna_v1_2026-11-05b.json` (rerun, 3 live calls, 0
  retries): Luna false on all 3 v1 rows. Pairs: vs-code 0.0,
  vs-human 0.333 (agreement on q2 only). Moved-needle vs round-2
  Luna 0/6 on the same 3 questions: no per-question across the
  board. Explicit non-conclusion at N=3; nothing pinned.
- Correction recorded at closeout: the rerun JSON's "both q1 runs"
  phrasing is superseded — round-2 ran FOUR q1 Luna-false runs
  (r1 + fresh1-3).
- Adversarial audit (closeout read, not a new run): q2 full
  agreement (real catch); q1 criterion mismatch — the report
  juxtaposes issue-2273 None-confusion with the API-docs false and
  declares `none detected`, a genuine grading-gap find, with the
  human PASS defensible only under terminal-state, not
  answer-completeness; q3 borderline — Luna overstates
  (tools/list+tools/call tokens ARE in Evidence; truly absent =
  request/response structure + how client learns definitions).
  Spec ambiguity stays open, now sharper: terminal-state vs
  answer-completeness, evidenced by q1.

## Regrade round — retrieval-round replay + ruling + Luna re-read (2026-11-05)

- `p2-retrieval-round.jsonl` (n=3, ids `p2-rr-<qid>`, pipeline
  `retrieval-round`, P2 at `01fdd76`): replayed over identical frozen
  docs through current P2 code (question-only retrieval, hop hygiene,
  density excerpts, link-target strip, link-only line drop). Zero live
  calls (9/9 retrieves `frozen:true`, seconds 0.008/0.004/0.005).
  `grade_round` P2 spec n=3 `{report-emitted:3}`; re-graded baseline/v1
  read-only for the table. A/B: flipped True all 9 rows all corpora;
  junk-cited 0 everywhere; Answer chrome q1 0/0, q2 2 lines (v1) to 0
  (rr, head `# undefined-name (F821)`), q3 residual confined to
  Evidence; report deltas rr-vs-v1 +87/+82/+71. Recorded in
  `eval-state.json`; baseline/v1/labels untouched.
- Draft labels (3, `draft-unconfirmed`): all PASS (q2 flipping v1 FAIL).
  Gate failure, controller-owned: the gate asked on summaries, Carlos
  had not seen the full reports. Ruling voided the same session
  (`0ecb222`, back to `draft-unconfirmed`, reasons untouched); full
  reports delivered as reading packets before re-asking. Lesson
  recorded: gate material goes out full, never summarized.
- Final ruling (Carlos 2026-11-05, on full reports, authoritative):
  all 3 FAIL, agreeing with Luna. `human-labels-p2.json` now 30
  total; the 3 rr rows confirmed FAIL with ruling reasons; 27 older
  labels byte-untouched.
- `judge_luna_rr_2026-11-05.json` (3 calls, 0 retries, no burst):
  Luna false on all 3 rr rows. Reasons are content-level: q1
  None-vs-False half unanswered with gap admitted and false/None
  conflict unadjudicated; q2 no F821-specific suppression guidance
  for TYPE_CHECKING/platform-branch names; q3 fragments without
  tools/list + tools/call flow. Corrected after the ruling to the
  confirmed FAIL basis: vs-code 0.0, vs-human 1.0 (kappa 1.0 per
  repo degenerate branch). Moved-needle vs v1 wave: no movement on
  any question. Explicit non-conclusion at N=3; nothing pinned.
- Round finding: the bar dispute resolved against terminal-state by
  the human's own read — stated gaps do not rescue unanswered
  halves. Next P2 work is retrieval depth for the missing halves
  (None-vs-False root behavior, F821 suppression docs,
  tools/list+tools/call flow) or a criterion revision, not more
  excerpt polishing.
- Follow-up the same day: the v1 ruling (q1 PASS, q2 FAIL, q3
  borderline) was made the same way, without reading. Re-taken on
  full reports, Carlos abstains as inconclusive on all three v1
  rows (`bca5db6`: source `withdrawn-inconclusive-reread`, bools
  kept for schema, reasons annotated). Consequence: the v1 Luna
  pairs (vs-human 0.333) are soft — the human basis is withdrawn,
  the file itself byte-untouched as an archived measurement.

## Wave harness — follow-up capture + replay (2026-11-05, ungraded)

- `trials/capture_followups.py` (durable harness, committed):
  live capture through PUBLIC p2 functions only (intake →
  plan_hops → retrieve(question, live=True) → for_question →
  retrieve each fired follow-up, cap 2, follow-up-overwrite
  tagging; gap-wave branch mirrored, not exercised — all 3
  questions hit curated follow-ups). `P2_CACHE=0` forced
  in-script, `P2_SEARCH_PRIMARY=exa`; P2 head
  `bbfec23b02f3ae48cf52cc88d2fef80875a3d2e9` (clean,
  read-only); `P2_EXTRACT=1` (enrichment on).
- Fixtures `fixtures/frozen-followup-q{1,2,3}.json` (21 docs
  total): q1 (`p2-q1-playwright-sandbox`) 5 docs / 2 queries
  (initial + 1 curated follow-up re chromium_sandbox None vs
  False); q2 (`p2-q2-ruff-f821`) 8 docs / 3 queries (initial +
  2 curated follow-ups, TYPE_CHECKING + per-file-ignores); q3
  (`p2-q3-mcp-tools`) 8 docs / 2 queries (initial + 1 curated
  follow-up re tools/list + tools/call). Live searches used:
  3 initial + 4 follow-up (cap 3+6); no retries, no partials.
  Every doc has non-empty text + `via_query` set;
  `query_doc_ids` covers all queries; zero single-word queries.
- `replay_wave()` (`trials/replay_p2.py`, additive only —
  `replay_fixture` byte-untouched): loads a wave fixture
  (refuses `error`-marked), intake + plan_hops for the plan
  step, one retrieve step per fixture query in order flagged
  `frozen: true` with `followup` derived by value comparison
  against the fixture question (`q != question`), `via_query`
  tags restored as archived (never recomputed), then
  grade→detect→synthesize via the same imports; `flipped`
  computed identically. Row shape = old rows + `report` +
  provenance `{mode: frozen-replay, fixture, pipeline}`.
- Determinism (`tests/test_wave_replay.py`, 2 passed): same
  wave fixture replayed twice in-process, rows identical
  ignoring seconds/at. Full suite: 139 passed + 1 skipped.
- Explicit NON-GRADING note: this round proves the rows
  reproduce — no `grade_round`, no `record_run`, no rows
  archived, eval-state untouched. Grading, ruling, and Luna on
  the wave rows belong to the next round (ids `p2-ff-<qid>`,
  pipeline `followup-frozen`).

## Wave grade — follow-up-frozen rows graded, ruled, re-read (2026-11-05)

- Rows `trials/p2-followup-frozen.jsonl` (ids `p2-ff-q1/q2/q3`,
  pipeline `followup-frozen`): `replay_wave` over
  `fixtures/frozen-followup-q{1,2,3}.json` (5/8/8 docs, P2
  `bbfec23`, `P2_EXTRACT=1`), zero live calls — 7/7 retrieves
  `frozen: true` (2/3/2 queries, `followup: true` 1/2/1),
  per-row seconds 0.004/0.002/0.002. Recorded via `record_run`
  (passed=3). Old rows/labels byte-untouched (`5d003d8`).
- Pipeline-vs-pipeline (rr `p2-rr-*` vs ff `p2-ff-*`) —
  OVERLAPPING SETS, NOT identical-docs: ff swaps in follow-up
  docs, so this is pipeline-vs-pipeline, never the
  identical-bed A/B. Verdicts/flipped report-emitted + True
  all 6 rows both sides; junk-cited 0 every row both sides
  (all cited score 1); chrome in Answer — q1 zero both, q2
  Skip-to-content 0 (rr) -> 1 line (ff, from the TC002
  follow-up doc — changes nothing), q3 Navigation Menu 1 both
  (ff drops Documentation Index, rr has both); Answer first
  lines ff: q1 issue-2273 None-vs-default thread, q2 TC004
  type-checking-block rule page, q3 2026-07-28 tools spec;
  follow-up docs in Answer top-3 on 3/3 ff rows (q1 3/3, q2
  3/3 led by TC004, q3 spec + sunpeak + deep-dive);
  report-length deltas ff-vs-rr q1 -2192 / q2 -690 / q3 -1193;
  `detect()` fired zero contradict steps all 6 rows.
  `grade_round` P2 spec: ff n=3, by_verdict
  `{report-emitted: 3}`, attribution `{}` (all rubric-pass);
  rr re-graded read-only, same.
- Drafts (full-report reads, source `draft-unconfirmed`,
  `629f88d`): q1 FAIL — None-vs-False difference never stated,
  decisive excerpt truncates at 'It appears'; False-explicit
  via Evidence pushes toward pass on the default half only.
  q2 FAIL — Answer never states F821 resolution/suppression;
  TC002 follow-up doc adds only the 'Skip to content' chrome
  line. q3 PASS (needle-moving candidate vs rr FAIL) — Answer
  quotes tools/list discovery, tool selection, tools/call
  invocation, listChanged subscription from follow-up docs.
- Ruling (Carlos 2026-11-05, full-report packets, `419286a`):
  FAIL / FAIL / PASS-barely. Reasons byte-identical to
  drafts, now `confirmed`; 30 older labels untouched.
- Luna re-read (`openai/gpt-6-luna`, same evidence shape,
  `.env` untouched, 3 live calls, 0 retries, `47cf2aa`):
  false / false / false. vs-code agreement 0.0; vs-human 2/3
  (kappa ~0 — agrees q1+q2, splits q3). Moved-needle vs the rr
  Luna wave (false/false/false): NO on all three — q3 did not
  flip despite human PASS. Explicit non-conclusion at N=3;
  nothing pinned.
- Correction `1096811`: rr judge file per-sample human bools
  true->false x3 — samples now consistent with the
  confirmed-FAIL pairs (vs-human 1.0) and labels.
- Suite 139 passed + 1 skipped at every commit of the round;
  P2 untouched at `bbfec23` throughout.
