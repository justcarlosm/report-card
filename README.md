# Report Card (P12 Eval Platform)

Report Card is an evaluation harness that grades AI agent runs against golden trajectories. It replays recorded runs, checks each run against a rubric for correct outcome, required steps, and step budget, and tracks reliability and cost over repeated trials.

## Why it exists

Unit tests verify code, not agent behavior. An agent can pass every test and still fail the task: skipping steps, producing plausible but incomplete output, or succeeding once and failing the next run.

Without recorded expectations, every prompt or model change risks a silent regression. There is no cheap, repeatable way to tell whether the agent got better or worse.

Report Card solves this by recording golden trajectories (input, steps, outcome) and grading new runs against them. A deterministic rubric checks the outcome, the required steps, and the step budget. A model judge adds a second opinion for fuzzy output. Failures are attributed to the first wrong step, and reliability floors pin the expected pass rate per failure class, so regressions turn red before they ship.

## How to use

Prerequisites: Python 3.12+, `uv`, and a clone of this repo. No `.env` file, API keys, or path configuration are needed for grading. Keys are only required for the optional live judge in step 5.

1. Run the test suite to verify the install and the regression gate:

```bash
uv run --group dev pytest -q
```

The suite must be green. This includes the gate that fails on regressions in the golden trajectories.

2. Grade a single run against a rubric:

```python
from p12_eval.grade import grade_run

spec = {"required_kinds": ["classify", "locate", "verify"], "budget": 8}
result = grade_run(steps, spec, flipped=True)
# -> {"pass": True/False, "reason": ...}
```

`steps` is the list of step dicts from the run, each with a `kind`. `flipped` is True when the run reached the desired end state. The rubric fails the run on a missing flip, an error step, a missing required stage, or an over-budget step count.

3. Grade a trial round (multiple runs as one corpus):

```python
from p12_eval.trial import grade_round

summary = grade_round(runs, spec)
# -> {"n": ..., "by_verdict": {...}, "cost_per": {...}, "attribution": {...}}
```

Each run needs `steps`, `verdict`, and either an explicit `flipped` bool or a `world` before/after block. The summary counts outcomes, averages cost per outcome, and attributes each failure to its first wrong step.

4. Check reliability floors for repeated trials:

```python
from p12_eval.repeat import summarize, meets_floors

summary = summarize(trials, classes, k=3)
passes = meets_floors(summary, floors, k=3)
```

`trials` maps each task to its list of pass bools across repeats. `floors` comes from `goldens/thresholds.json`. New goldens land in dev by default and are promoted to test only when the gate is frozen for that class.

5. Optional: enable the live model judge for fuzzy output:

```bash
cp .env.example .env  # then fill in keys, never commit .env
```

```bash
P12_JUDGE_MODEL=<model-from-another-family> \
P12_JUDGE_API_KEY=<key> \
uv run --group dev pytest tests/test_judge_live.py -q
```

Without these variables the judge tests skip, and deterministic grading still works. Pass credentials inline per run, never commit them to `.env`.

The TypeSafe score variant uses the same pattern with `TYPESAFE_API_KEY` and `TYPESAFE_MODEL`.

## Layout

- `src/p12_eval/` — `schema`, `loader`, `harvest`, `evaluate`, `grade`,
  `world` (end-state assertions), `judge` (+ `judge_typesafe`), `repeat`
  (pass@k/pass^k, cost per flip), `attribute` (first-wrong-step),
  `trial` (round grading), `state` (`eval-state.json` trend history)
- `goldens/` — append-only golden trajectories; `sets.json` (dev/test
  split), `thresholds.json` (per-class floors, provisional)
- `trials/` — trial corpora (`trial4-runs.jsonl`, `p4-v2-flip.jsonl`),
  human labels, agreement scripts, and the P5 desk runner
  (`trials/p5_desk_run.py`, see P5)
- `eval-state.json` — trend history (git-tracked)
- `docs/plans/2026-10-10-p12-v1.md` — v1 plan; `V1-GAPS.md` (G1–G8 closed),
  `HARVEST.md` (golden harvesting)

## Relation to siblings

P12 grades everyone: P2 trajectories (flip + citation gate), P4
trajectories (red-to-green flip or justified terminal state), P5 desk
output (human-agreement overlap). Direction is one-way: agents emit
trajectories, P12 scores them. The one exception is `trials/p5_desk_run.py`,
which lives here but executes P5's SPEC — it moves to P5 when the
LangGraph build lands.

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
- Floors decision (Task 6, measured 2026-10-26): per-class trial N after
  last-wins dedupe is ruff-F821-selfref=1, lint=1, test-failure=1 —
  no class reaches the >=3 bar, and all 3 runs are skips
  (fix-skipped=1, diagnosed stops=2; attribution `{verify: 3}`, nothing
  reached verify). No floors pinnable: `goldens/thresholds.json` stays
  `{"unclassified": 0.95}` provisional, and `meets_floors` (shipped in
  `repeat.py`) stays unwired — pinning from all-skips would enshrine
  zero, and wiring without pinnable floors changes gate semantics for
  no gain.
- Provisional list: all three classes unpinned, judge live call
  unexercised, non-code goldens = 1.
  Next: P4 v2 flip, then re-trial to N>=3 per class.

## Flip calibration addendum (2026-10-26, P4 v2 first real flip)
- Corpus 5 -> 6: `trials/p4-v2-flip.jsonl` (2 runs, golden
  `hermes-agent-37856821721-ci-1`, frozen SHA
  `ca281b909151192bb77d4a932351307508c59d3b`, P4 commit
  `09650c8d8a47dc687a7b0cf2185f3a8520f9cea1`) + 1 label in
  `trials/human-labels-v2.json` (flip to verified green = pass,
  criterion justified-terminal-state, 6xquote: 2 runs x 3
  `method=quote` fixes, MAX_ITERATIONS=3 cap, verify green both cycles).
- Shipped `trial.grade_round` over the flip runs, spec
  `{required_kinds: [classify, locate, verify], budget: 8}` —
  printed output:
  `{"attribution": {}, "by_verdict": {"fix-pr-drafted": 2},
  "cost_per": {"fix-pr-drafted": 0.201}, "n": 2}`.
  Per-run shipped `grade_run`: both `flipped: True`, `rubric-pass`
  (8 steps each, all required kinds present, within budget).
- Code-vs-human over all 6 labeled samples via shipped
  `judge.agreement` / `judge.cohens_kappa` — printed outputs:
  agreement `0.3333333333333333`, kappa `0.07692307692307689`.
  Code `[F,F,F,F,F,T]`, human `[T,T,F,T,T,T]` (old 5 recomputed with
  shipped `grade_run`: all `no-flip` fails, as recorded above).
- Caveat: at N=6 this kappa is noise, not a result, and the model
  judge is still unexercised (no credential), so this is code-vs-human
  agreement only. Do not cite 0.077 as calibration.
- No threshold/gate change: 1 flip in 1 class does not meet N>=3 per
  class; floors decision stays with Task 5.

## V2 round (2026-11-04): second agent family graded, first floor pinned, judge calibration attempted

- `_flipped` honors an explicit boolean (`bc84d2f`): P2 rows grade on
  their own `flipped` signal; P4 verdict/world inference untouched.
  Gate glob narrowed to `goldens/*-seed` plus allowlist
  (`test_gate.py`): the gate assumed every goldens JSONL is a
  Trajectory and failed on the question-spec schema.
- P2 grading (`c2986e9`, `454dc94`, `15dcc45`):
  - Stub baseline `trials/p2-stub-baseline.jsonl` (n=3, deterministic
    run-twice identical): `grade_round` n=3, by_verdict
    `{report-emitted: 3}`, cost_per 0.0s, attribution `{}`. All 3
    rubric-pass; no contradict steps, adjudication vacuous; stub
    untuned (contrary to the plan's report-missing guess, the stub
    synthesizer always emits >=3 bracket citations — recorded as-is).
  - Live round 1 `trials/p2-live-round1.jsonl` (n=6 = 3 capability +
    3 q1 reliability repeats, Exa primary, cache on): n=6,
    by_verdict `{report-emitted: 6}`, cost_per 4.19s, attribution
    `{}`; all 6 rubric-pass. Cache-hit caveat: the 3 q1 reps ran at
    ~0.01s (0.017/0.009/0.007s) — honestly recorded, not a real
    reliability signal.
  - Fresh repeats `trials/p2-live-round1-fresh.jsonl` (n=3, P2_CACHE=0,
    3.771/3.226/3.480s all >1s proving freshness): n=3, all
    report-emitted rubric-pass, cost_per 3.49s. 7-run q1 agreement
    (r1 + 3 cache-hit reps + 3 fresh) unanimous flipped True.
  - Labels `trials/human-labels-p2.json` are all `draft-unconfirmed`
    (stub 3 + live 9, all human_pass=true) — awaiting Carlos
    confirmation; excluded from the judge experiment until confirmed.
- First floor (`99dda62`): `trials/p4-v2-selfref-round.jsonl` (6 rows
  = 3 trials x 2 cycles, all fix-pr-drafted flips, seconds
  0.146-0.263, frozen SHA `ca281b9`, read-only disposable checkouts).
  Class pool N=8 cycle-rows from 4 trial-units (6 new + 2 pre-field
  `p4-v2-flip.jsonl` rows, which lack `seconds`/`breakage_class` and
  are attributed by golden id), flips=8, pass_pow_3=1.0, floor
  1.0-0.05=0.95. `thresholds.json` now
  `{"unclassified": 0.95, "ruff-F821-selfref": 0.95}`.
  `tests/test_floors_live.py` wires `meets_floors` (True).
- Judge experiment (`6557615`, `trials/judge_human_criterion_2026-11-04.json`,
  N=6 confirmed labels, P2 drafts excluded): deepseek-flash
  with-criterion stayed duplicate of code (model-vs-code 1.0/1.0,
  model-vs-human 0.333/0.077 — identical to the Oct 28 Luna numbers,
  so the criterion spec field did not move the judge on these 6).
  Rule: no citing 0.077 or Jev@0.5 as calibration; N stated everywhere.
  Open probe: gpt-6-luna-with-criterion rerun (model identity is
  confounded with the criterion condition this round).
- Provisional list after V2: floors — selfref pinned at 0.95, all
  other classes unpinned; judge uncalibrated at credible N (second
  column still a duplicate); P2 labels draft-unconfirmed awaiting
  Carlos; reliability on P2 breadth still thin (only q1 repeated;
  q2/q3 single runs).

## Evidence round (2026-11-04): reports archived, judges re-tested with full evidence

- Round-2 corpus `trials/p2-live-round2.jsonl` (n=6 rows = q1/q2/q3
  capability + 3 q1 reliability repeats, Exa primary, `P2_CACHE=0`,
  provenance `live-fresh-cacheoff`): `grade_round` n=6, by_verdict
  `{report-emitted: 6}`, cost_per 8.93s, attribution `{}` (6/6
  rubric-pass). Per-run seconds proving freshness: q1-r1 12.625,
  q2-r1 10.669, q3-r1 10.436, q1-fresh1 7.053, q1-fresh2 7.141,
  q1-fresh3 5.634 (none under 1s, no cache-leak flags). Report
  lengths 4689-4859 chars/row (q1 4689 x4 byte-identical repeats,
  q2 4712, q3 4859); every row >= 200 asserted pre-write. 6 drafts
  recorded, 6 labels drafted (`f7253ca`).
- Luna-with-reports (`trials/judge_luna_round2_2026-11-04.json`,
  N=6 confirmed labels, judge `openai/gpt-6-luna`, 6 live calls, 0
  errors): model-vs-code 0.0/kappa 0.0, model-vs-human 0.0/kappa 0.0
  — Luna failed all 6 rows on substantive verified-real grounds
  (q1: no synthesized None-vs-False answer, conflicting default
  claims unadjudicated; q2: evidence list without explaining F821
  or its fix; q3: evidence list without explaining MCP tool
  exposure), zero `report:null` reasons. Report-null artifact fails
  went 4/9 human-pass rows (V2 trail-only) to 0/6 by construction,
  but human-pass fail rate went 4/9 to 6/6: full evidence did not
  move Luna toward pass (not a paired comparison — same 3
  questions, different runs). Non-conclusion at N=6; nothing pinned
  (`1779bf1`).
- Jev-with-reports (`trials/judge_typesafe_round2_2026-11-04.json`,
  model `jev-1.13.0`, 6 live calls, 0 errors): per-row scores
  q1-r1 0.57, q2-r1 0.34, q3-r1 0.29, q1-fresh1 0.62, q1-fresh2
  0.62, q1-fresh3 0.63 (conf 0.32-0.58). Round-2 thresholds: @0.5
  vs-human 4/6 and vs-code 4/6; @1.0 0/6 both; @1.5 0/6 both
  (kappa degenerate, all-pass reference columns). Oct 28 P4 table
  restated for comparison (archived, zero new calls): @0.5 vs-human
  6/6 vs-code 2/6; @1.0/@1.5 vs-human 2/6 vs-code 6/6.
  Overfitting warning stands: fitting a threshold on N=6 would be
  overfitting; pin nothing (`8ff2487`).
- Final ruling (Carlos 2026-11-04, authoritative, closes the
  criterion-threshold dispute): STAND BY ALL 6 PASSES. Both judges'
  fails on round-2 stand recorded as threshold disagreement with
  human ground truth, not as ground-truth change. q1 has Jev
  corroborating the human pass; q2/q3 have both judges failing and
  the human passing anyway. The q1 report contains a surface
  default-value conflict (issue 2273 vs API docs) that is
  unadjudicated — recorded as zero contradictions
  flagged/adjudicated, not zero contradictions anywhere. Named open
  spec question for future rounds (not resolved here): the spec
  field never states whether good sources rescue co-cited junk or
  whether evidence-lists without synthesis prose can pass.
- Three-reader slate on round-2 (N=6 rows): human 6/6 pass, Luna
  0/6, Jev@0.5 4/6.
- Provisional list after the evidence round: judge uncalibrated at
  credible N (second column still disagrees with ground truth);
  spec-field ambiguity open (see above); broader floors await agent
  capability (only selfref pinned at 0.95); P5 feed blocked (no
  LangGraph build yet).

## Cite-filter round 3 (2026-11-04): junk citations eliminated, all 6 confirmed

- Round-3 corpus `trials/p2-live-round3.jsonl` (n=6 rows = q1/q2/q3
  capability + 3 q1 reliability repeats, Exa primary, `P2_CACHE=0`,
  provenance `{mode: live-fresh-cacheoff, pipeline: cite-filter-v1}`):
  `grade_round` n=6, by_verdict `{report-emitted: 6}`, cost_per
  6.07s, attribution `{}` (6/6 rubric-pass). Per-run seconds proving
  freshness: q1-r1 6.879, q2-r1 7.551, q3-r1 4.934, q1-fresh1 4.517,
  q1-fresh2 6.005, q1-fresh3 6.531 (none under 1s, no cache-leak
  flags). Report lengths 4241-4827 chars/row (q1 4510 x4
  byte-identical repeats, q2 4241, q3 4827); every row >= 200
  asserted pre-write (`ccaaee2`).
- Junk-cited totals (cited ids with grade score 0, computed from
  archives, independently verified): round-2 total 10 (q1-r1 2,
  q2-r1 2, q3-r1 0, q1-fresh1/2/3 2 each) vs round-3 total 0 (all
  six rows 0; score-0 docs still retrieved and kept in Evidence,
  excluded from Citations).
- Honest-consequence rows: none (all six round-3 rows flip True; no
  carrying doc scored 0 forced a flip loss).
- Final ruling (Carlos 2026-11-04, authoritative): all 6 round-3
  drafts CONFIRMED PASS as drafted (`human-labels-p2.json` now 24/24
  `confirmed`).
- Known caveat (recorded, not fixed): reports remain evidence lists
  without synthesis prose; Sonia's q3 complaint stands unaddressed
  by this round (citation fix only).

## Synthesis round (2026-11-05): frozen replay + Answer section, A/B graded

- Frozen fixtures `trials/fixtures/frozen-docs-q{1,2,3}.json` (12 docs
  x3, Exa primary, 9 retrieval sequences, queries `[question] +
  hops` via public `retrieve(q, live=True)`): determinism proven by
  double-run identical replay; rows carry retrieve steps flagged
  `frozen: true` (`f3e4ae4`).
- Baseline `trials/p2-frozen-baseline.jsonl` (n=3, pipeline `template`,
  per-row seconds 0.005/0.002/0.002, zero live calls) vs v1
  `trials/p2-frozen-v1.jsonl` (n=3, pipeline `synth-v1`, p2 v1 code
  `3a84512`, seconds 0.006/0.002/0.002) over identical frozen docs
  (`36aecf3`, `5aa0275`).
- A/B (computed from archives): junk-cited 0 both corpora (q1 11
  cited / 1 zero-score kept in Evidence; q2 9 cited / 3 zero-score
  excluded; q3 12 cited / 0 zeros). Answer absent baseline, present
  v1 (3 bullets each, all 9 excerpts <=500 chars: q1 495/477/496, q2
  499/411/494, q3 496/496/490). Open conflicts `none detected` all
  3 v1 rows (`detect()` fired zero contradict steps). Flipped True
  all 6 rows. Report-length deltas v1-base: q1 +1799 (4685->6484),
  q2 +1741 (4241->5982), q3 +1888 (4667->6555). `grade_round` P2
  spec n=3, by_verdict `{report-emitted: 3}`, attribution `{}` (all
  rubric-pass).
- Drafts (strict first read of v1 Answers): q1 PASS, q2 FAIL (Answer
  never states what F821 detects; excerpts are page-chrome
  boilerplate + marketing copy), q3 PASS borderline. Final ruling
  (Carlos 2026-11-05, authoritative): all 3 v1 drafts CONFIRMED as
  drafted (`human-labels-p2.json` now 27 total, 24 older
  byte-untouched; reasons unchanged) (`4b0f270`).
- Luna re-read (`openai/gpt-6-luna`, criterion via spec field, no
  `src/` changes): first wave hit a transient provider burst (3
  judge-errors, file retained unmodified); rerun spent 3 live calls,
  0 retries (`9a2624e`). Luna false on all 3 v1 rows: vs-code 0.0,
  vs-human 0.333 (agreement on q2 only). Moved-needle vs round-2
  Luna on the same 3 questions: no on all 3 (v1 false everywhere;
  round-2 false on all 4 q1 runs — r1 + fresh1-3 — and the q2/q3
  runs). Explicit non-conclusion at N=3; nothing pinned.
- Adversarial audit of the Luna verdicts: q2 is full agreement (a
  real catch — the Answer genuinely fails). q1 is a criterion
  mismatch, and a genuine grading-gap find: the report juxtaposes
  the issue-2273 None-confusion with the API-docs false-default and
  declares `none detected`; the human PASS is defensible only under
  the terminal-state criterion, not answer-completeness. q3 is
  genuinely borderline: Luna overstates — "`tools/list` and
  `tools/call` tokens ARE in Evidence; truly absent = request/response
  structure + how client learns definitions" — so the fail rests on
  the absent half, not the claimed omission. The spec ambiguity
  stays open, now sharper: terminal-state vs answer-completeness,
  evidenced by q1.
- Supersessions and corrections recorded at closeout: the committed
  rerun JSON's "both q1 runs" phrasing is superseded — round-2 ran
  FOUR q1 Luna-false runs (r1 + fresh1-3); label counts are 27
  total / 24 older untouched; q3 stands borderline per the
  overstatement correction above.
- Provisional list after the synthesis round: judge uncalibrated at
  credible N; spec-field ambiguity open (terminal-state vs
  answer-completeness); broader floors await agent capability (only
  selfref pinned at 0.95); P5 feed blocked. Banked hardening items
  (named, owned, NOT implemented — docs only): harness absolute p2
  `sys.path` → env-var-with-fallback (p12); determinism test is
  q1-only → parametrize over q2/q3 (p12); empty-Answer
  no-qualifying-sources fallback line (p2); Evidence None-grade
  alignment with the Answer filter (p2).

## Wave-grade round (2026-11-05): follow-up-frozen rows graded, ruled, Luna re-read

- Rows `trials/p2-followup-frozen.jsonl` (ids `p2-ff-q1/q2/q3`,
  pipeline `followup-frozen`): `replay_wave` over the
  follow-up fixtures (5/8/8 docs, P2 `bbfec23`), zero live
  calls, recorded via `record_run` (passed=3) (`5d003d8`).
- Pipeline-vs-pipeline vs rr rows — OVERLAPPING SETS, NOT
  identical-docs (ff swaps in follow-up docs): flipped True
  all 6 rows both sides, junk-cited 0 everywhere, follow-up
  docs in Answer top-3 on 3/3 ff rows. q2's TC002 follow-up
  doc contributes only a 'Skip to content' chrome line.
  `grade_round` P2 spec: ff n=3, by_verdict
  `{report-emitted: 3}`; rr re-graded read-only, same.
- Drafts (full-report reads, `629f88d`): q1 FAIL (harder
  None-vs-False half unanswered), q2 FAIL (F821
  resolution/suppression never stated), q3 PASS
  (needle-moving candidate — Answer quotes the tools/list +
  tools/call flow from follow-up docs).
- Final ruling (Carlos 2026-11-05, authoritative, on
  full-report packets): FAIL / FAIL / PASS-barely — reasons
  byte-identical to drafts, now `confirmed` (`419286a`).
- Luna re-read (`openai/gpt-6-luna`, 3 live calls, 0 retries,
  `47cf2aa`): false / false / false — vs-code 0.0, vs-human
  2/3 (kappa ~0). Moved-needle vs the rr Luna wave: NO on all
  three — q3 did not flip despite human PASS. Explicit
  non-conclusion at N=3; nothing pinned.
- Correction `1096811`: rr judge file per-sample human bools
  fixed to the confirmed-FAIL basis (vs-human 1.0).
- Round finding: surfacing moved the human on q3 (rr FAIL ->
  ff PASS-barely) but did not move the judge — the season's
  needle-moving event did not occur. Next P2 work is retrieval
  depth for the missing halves or a criterion revision, not
  more excerpt polishing.

## Harness notes

- Run tests via `uv run --group dev pytest` (bare `pytest` lacks the module).
- `goldens/` is append-only, so duplicate ids exist and the loader double-counts; consumers must dedupe last-wins.
- `Trajectory` retains the `world` field (`src/p12_eval/schema.py`).
