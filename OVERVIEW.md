# P12 Eval Platform — Overview

What P12 is, why it exists, what was built (V0 + V1), how it works,
and what comes next. Written 2026-10-10 after the V1 closeout.

## 1. What P12 is

P12 is the eval and regression-gate layer for the P4 CI triage agent
(`dev/ai-eng/p4-triage/`). P4 takes a failing hermes-agent CI run in and
produces a fix PR out, through a loop of intake, classify, locate, fix,
verify, emit, pr. P12 answers one question about that loop: **does it
still work, with a number we can trust?**

Concretely P12 is a small Python package (`src/p12_eval/`, stdlib only,
pytest) plus git-tracked data files:

- `goldens/` — golden trajectories (JSONL), the dev/test set index,
  per-class gate floors.
- `eval-state.json` — trend history of gate runs.
- `tests/` — the suite, which doubles as the regression gate.

What P12 is not: it is not a per-step verifier inside the agent loop
(P4's own `verify` stage does that with real checkers), not a dashboard,
not a model judge service. It grades finished runs from outside the
agent's process.

## 2. Why it exists (reasoning)

A language-model agent does not fail like normal software. It produces
fluent, confident output that may be wrong, and reading one good run
tells you nothing about the next hundred. P12 replaces "it looked fine
in the demo" with "it flips red to green on N of M recorded failures,
and the new version is not measurably worse."

The design follows two articles by Sergii Makarevych (Oct 2026, fetched
via bird 2026-10-10): "Evals: how to know whether an AI system actually
works" (single-answer systems) and "Agentic evals" (tool-calling agents).
Their prescriptions, as applied here:

1. **Grade what the agent changed, not what it said.** A reply-only
   grader passes a do-nothing agent on every task. P12's rubric checks
   the flip (checker went red to green), required stages, no error
   shortcut, step budget — the reply is last or absent.
2. **Capability vs reliability are different numbers.** Solved at least
   once (pass@k) vs solved every time (pass^k), per breakage class.
   One headline average hides a 1.00 on refusals and a 0.00 on
   escalations.
3. **A failure is a step, not a score.** Every failing run gets a
   first-wrong-step label; fix the most common kind first.
4. **The judge is a second column, never the gate.** A model judge gets
   trail + state diff + gold spec, must be a different family from the
   agent, and publishes agreement/kappa against the code grader. Under
   0.6 they measure different things.
5. **Price the successes, not the episodes.** Cost per passing run, by
   class. Average cost per episode rewards giving up early.
6. **The grader runs after the agent, outside its process.** Anything
   the agent can reach during its run, it will eventually satisfy
   without doing the job. P12 never hooks into P4's loop mid-run.
7. **Gold answers are the most valuable asset.** Inputs with expected
   end states, written before any run, split into dev (tuning) and test
   (reporting) sets.

Two session decisions worth recording because they shaped the build:

- **Final-result eval, not per-step.** P12 evaluates finished
  trajectories. Mid-run verification belongs to P4's verify stage.
  Calling P12 after each green step would put the grader inside the
  agent's process and break principle 6.
- **Quality has three layers.** Outcome (binary, gates), path quality
  (stages/budget, gates), output quality (judge reads, human labels
  calibrate the judge — does not gate). Unit tests are layer 1 for
  code; they are necessary but not sufficient (a self-import "fix"
  satisfies the checker shape while being the bug). For non-code tasks
  (e.g. an article), specifiable taste goes into the input requirements
  as checkable assertions; the rest is judge + human reads, and each
  revision request is a new episode with a tightened spec.

## 3. History

### V0 — 2026-10-08: golden trajectories, objective replay, gate

Built in one session from scaffold to closeout (commits `74ebf5b`
through `bb8c09c`):

- Scaffolded src-layout package, pytest with `pythonpath=["src"]`.
- `schema.py`: Trajectory dataclass (id, input, steps, outcome,
  provenance), JSONL round-trip.
- `loader.py`: golden file loader with line-pinned errors.
- `harvest.py`: `tail_lines` helper; `HARVEST.md` manual procedure —
  goldens harvested by hand with `gh`, 200-line tails max, run ID in
  provenance, `goldens/` append-only.
- `evaluate.py`: objective evaluator (signal-in-tail / exit-code
  match), no judge by explicit decision.
- `classify.py`: failure classification PASS / REGRESSION / STALE /
  FLAKE / NEW.
- `state.py`: `eval-state.json` trend history (runs + failureHistory).
- Gate: `tests/test_gate.py` replays every golden through `evaluate`
  with one flake retry, asserts zero regressions.
- Data: 11 seed goldens from real hermes-agent CI failures
  (`c7865a3`, sharpened in `7b2c58d`).

V0 done criteria, all met: ≥10 seed goldens all green at harvest,
pytest fully green including the gate, gate proven to catch a
regression (mutation check), `eval-state.json` has a recorded run.
Explicitly deferred to v1: LLM-as-judge, trajectory-quality grading,
prompt-diff attribution, dashboards.

### V1 gap analysis — 2026-10-10 morning

The one-line v1 scope was mapped against the agentic-evals article and
written up as `V1-GAPS.md`: 8 gaps (G1 judge without evidence ladder,
G2 no trajectory rubric, G3 manual attribution, G4 no dashboard
numbers, G5 no dev/test split, G6 no cost tracking, G7 undefined
gates, G8 unrecorded anti-hacking) plus a minimal acceptance list.
During the same discussion, non-code support (world-snapshot
end-state assertions) was added to the scope.

### V1 plan — 2026-10-10

`docs/plans/2026-10-10-p12-v1.md`: 13 TDD tasks (1–12 plus 4b for
non-code), each with objective, exact files, failing-test-first steps,
commands, and commit message. Written under the writing-plans skill.

### V1 execution — 2026-10-10

Executed under subagent-driven-development: fresh subagent per task,
spec-compliance review then code-quality review per task, sequential
commits (`dc23754` through `93f5de7`). Final integration review:
READY. Suite went 21 → 58 tests, all green throughout (no red commit
landed).

Two plan defects were caught by implementers and ruled on rather than
worked around:

1. Task 3: the over-budget test fixture contained none of the required
   stages, so with the mandated check order it failed as missing-stage
   instead of over-budget. Ruling: keep the check order (deliberate
   semantic), fix the fixture to include all stages while exceeding
   budget. Recorded in commit `a60e43e`'s body.
2. Task 8: the plan asserted `pass_at_k([T,F,F],1) == 1.0`; hand
   computation (subset-mean and unbiased estimator agree) gives 1/3.
   Probed without committing, then fixed the test value. Recorded in
   commit `bc43ae1`'s body; plan doc corrected too.

A third deviation (Task 8 probe added `ValueError`/clamping/`tasks`
omissions beyond spec) was caught by spec review (FAIL) and corrected
in `8ab28f4`, then re-reviewed to PASS. The review loop earned its keep.

## 4. Implementation

Modules (`src/p12_eval/`, ~350 lines total):

| Module | Role | Key function |
|---|---|---|
| `schema.py` | Trajectory dataclass, schema v2 (v1-compatible) | `from_jsonl` / `to_jsonl` |
| `loader.py` | Golden loading + dev/test index | `load_goldens`, `golden_set` |
| `harvest.py` | Tail helper for manual harvest | `tail_lines` |
| `evaluate.py` | Objective CI evaluator, no judge | `evaluate` |
| `classify.py` | Run classification | `classify` |
| `evidence.py` | Anti-hacking audit record | `collect`, `resolve_sha` |
| `grade.py` | Trajectory rubric (flip, stages, budget) | `grade_run` |
| `world.py` | Non-code end-state assertions | `check_end_state` |
| `attribute.py` | First-wrong-step labels | `first_wrong_step` |
| `state.py` | Trend history + attribution counts | `record_run` |
| `repeat.py` | Reliability math, cost, floors | `pass_at_k`, `pass_pow_k`, `summarize`, `cost_per_pass`, `meets_floors` |
| `judge.py` | Judge interface + calibration math | `build_evidence`, `agreement`, `cohens_kappa`, `model_judge` (env-gated stub) |

Data files:

- `goldens/hermes-agent-seed.jsonl` — 11 CI-failure trajectories,
  append-only, unmodified by eval runs.
- `goldens/sets.json` — id → dev/test (one pin; unknown ids default
  to dev, never reported).
- `goldens/thresholds.json` — flat class → pass^k floor
  (`{"unclassified": 0.95}`, provisional, see §6).
- `eval-state.json` — runs, failureHistory, cumulative attribution
  counts. Written only via `record_run`, never by hand.

Workflows:

- **Harvest** (HARVEST.md): `gh run view`, tail 200 lines, build
  Trajectory with breakage_class + evidence + cost seconds, append to
  seed file, suite stays green. New goldens land in dev.
- **Gate** (`tests/test_gate.py`): replay every golden, one flake
  retry, zero regressions or red. Proven by mutation (break a signal
  → red → restore → green, seed verified unmodified).
- **Trial round**: replay each golden N times from the same inputs,
  `summarize` per class at chosen k, `cost_per_pass` in seconds,
  `record_run` with attribution labels, floors = measured pass^k
  minus margin.
- **Grading a P4 run end to end**: flip from the checker (code) or
  `check_end_state` over before/after snapshots (non-code) →
  `grade_run` for stages/budget → `first_wrong_step` on failure →
  judge (when wired) reads trail + diff + spec as second opinion.

## 5. Current state and numbers (2026-10-10 closeout)

- Suite: 58 passed. Commits: 38 total, 16 forming the v1 sequence.
- Goldens: 11, all passing replay, all `unclassified` (no
  breakage_class backfill yet).
- Trial round: 3x deterministic replay, zero variance by construction
  (`evaluate` is pure over stored trajectories) — recorded as fact,
  not a reliability finding.
- Floors: k=1 provisional only; k=3 floors await live P4 trials.
- Judge: interface + kappa shipped; model call env-gated
  (`P12_JUDGE_MODEL`); no calibrated run yet.
- Attribution: counter infrastructure shipped; `{}` until live runs.

## 6. What's next (in priority order)

1. **Backfill `breakage_class` on the 11 seeds** (harvest rule already
   requires it going forward). Unlocks per-class numbers.
2. **Live P4 trial round**: 3–5 real triage runs per golden-class
   task, real variance, pin k=3 floors, first attribution counts.
3. **First calibrated judge run**: wire `P12_JUDGE_MODEL` (different
   family from the agent's), human-label a sample of runs, publish
   agreement + kappa.
4. **First non-code golden** (e.g. article draft task with
   equals/changed/unchanged/absent assertions) to prove the Task 4b
   path end to end.
5. **Token/call cost logging** when the P4 loop exposes counters
   (seconds only today).
6. **Dashboards** once numbers 1–3 exist (the v1 scope item still
   open).

## 7. References

- Makarevych "Evals" + "Agentic evals" articles (full text in
  `~/.hermes/cache/scratch/serma-prev-article.md`,
  `serma-article.md`).
- `V1-GAPS.md` — gap analysis + closure map (gap → commits).
- `docs/plans/2026-10-10-p12-v1.md` — implementation plan with all
  13 tasks.
- `README.md` — shipped v1 scope. `HARVEST.md` — harvest rules.
- P4 agent: `dev/ai-eng/p4-triage/` (loop, README grading notes).
- Key commits: `bb8c09c` (v0 closeout), `dc23754` (schema v2),
  `a60e43e` (rubric), `a0e57f8` (non-code), `bc43ae1` (reliability),
  `0fecc95` (judge), `93f5de7` (v1 closeout).
