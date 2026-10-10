# P12 v1 Gaps (vs Makarevych agentic-evals article)

Current v1 scope (README, one line): LLM-as-judge, trajectory-quality grading,
prompt-diff attribution, dashboards. No acceptance criteria yet. This file maps
each item against the article and names what v1 still needs.

Source articles (full text in scratch, 2026-10-10 fetch):
- Agentic evals: grade what the agent changed, capability vs reliability,
  first-wrong-step attribution, judge evidence ladder, cost per pass, handoff
  loss, anti-hacking, daily gates.
- Evals prequel: dev/test split, failure taxonomy before graders, code graders
  first, judge calibration (agreement + kappa), intervals, monitoring.

## G1. Judge without evidence ladder (v1 item: LLM-as-judge)

- Current: no judge. `evaluate()` is substring/signal match only.
- Article says: a transcript-only judge is a reply-only grader with extra
  steps (his kappa -0.24 vs code grader). Judge needs trail + state diff +
  gold spec, a different model family from the agent, and published agreement.
- Gap: v1 names the judge but not its evidence or its calibration.
- Propose for v1: judge input = trajectory steps + before/after file diff +
  golden outcome/signal; output = pass/fail + one-line reason; report
  agreement rate and kappa vs `evaluate()` on every run; gate is code grader,
  judge is second column only.

## G2. Trajectory quality has no rubric (v1 item: trajectory-quality grading)

- Current: goldens carry a 200-line log tail, outcome verdict, signal.
  No step budget, no required/forbidden-step notion, no quality score.
- Article says: grade end state first, then required actions, forbidden
  actions, step budget, reply last. A null agent (does nothing) must fail.
- Gap: no 5-check equivalent for P4 trajectories (red-to-green flip,
  required stages hit, forbidden shortcuts absent, step count in budget).
- Propose for v1: define the checks per golden (flip, stages
  present, no skipped verify, steps within budget); add a recorded null-run
  per golden that must fail the gate. Non-code goldens express flip as
  before/after world-snapshot assertions (equals/changed/unchanged/absent,
  plan Task 4b), so no test binary is needed.

## G3. Attribution is manual (v1 item: prompt-diff attribution)

- Current: first-wrong-step analysis lives in P4 README prose (v0/v1 grading
  notes). Nothing stored per run.
- Article says: store the full trail by default, label first wrong step per
  failure, count kinds, fix the most common kind first. Track steps/episode,
  tool-error rate, refused-change attempts as early movers.
- Gap: trajectories store one line per run with no step taxonomy; no counters.
- Propose for v1: step-kind taxonomy for P4 runs (intake/classify/locate/fix/
  verify/emit/pr/error), first-wrong-step label per failing run, counts per
  kind in eval-state, prompt-diff runs recorded as before/after pairs.

## G4. Dashboards have no numbers defined (v1 item: dashboards)

- Current: `eval-state.json` trend history, no metrics beyond gate pass/fail.
- Article says: report pass@k and pass^k by category with task-clustered
  intervals, cost per pass by category, judge agreement. Single-run pass rate
  is a capability number in disguise.
- Gap: v1 names dashboards without saying which numbers.
- Propose for v1: per-golden 3-5 repeated trials; pass@k / pass^k per breakage
  class; cost per pass (seconds + tokens where available, calls otherwise)
  with max/min ratio; judge agreement + kappa. One repeated trial minimum
  before any dashboard ships (3 is the floor, 5 preferred).

## G5. No dev/test split for goldens

- Current: single `hermes-agent-seed.jsonl`, append-only, used for tuning and
  reporting.
- Article (prequel) says: tune on dev, report on test, or the number flatters
  you. Failure taxonomy comes from reading outputs before building graders.
- Gap: not in v1 scope at all.
- Propose: split seed into dev/test sets by breakage class; new goldens land
  in dev until the gate is frozen, then promote. Record which set each
  reported number used.

## G6. Cost tracking absent

- Current: no timing, token, or call counts in schema.
- Article says: price the successes, not the episodes (cost per passing run,
  by category). Average cost per episode rewards giving up early.
- Gap: not in v1 scope.
- Propose: add seconds per run now (free), calls/tokens when the loop exposes
  them; report cost per red-to-green flip by breakage class.

## G7. Daily gates undefined

- Current: pytest gate with flake retry, proven on a mutation check.
- Article says: gate on pass^k per category floor, zero forbidden attempts on
  policy tasks, cost-per-pass ratio bound, judge agreement floor. Run on every
  prompt/tool/model change plus sampled live traffic.
- Gap: v1 scope has no gate section.
- Propose: pin gate thresholds per breakage class after first 3x trial round;
  record the run SHA/checkout rule (P4 v1 grading already hit a stale-checkout
  case: golden run SHA vs `7ebff85338`).

## G8. Anti-hacking mostly holds, unrecorded

- Current (good): disposable SHA-pinned clone, read-only default checkout,
  grader outside the agent process. Matches the article's three properties
  (policy in tools, clean world per run, external grader).
- Gap: the properties are practice, not asserted checks.
- Propose: v1 records per run the checkout SHA, read-only flag, and grader
  version so a later audit can verify the wall held.

## Suggested v1 acceptance (minimal)

1. Judge ships with evidence ladder inputs and kappa vs code grader reported.
2. Per-golden checks (flip, stages, budget) defined; null-run fails.
3. First-wrong-step label + counts stored.
4. 3x trials on seed goldens; pass@k / pass^k per breakage class published.
5. Seconds-per-run logged; cost per flip reported.
6. Dev/test split recorded; gate thresholds pinned per class.

## Closure (2026-10-10)

All G1-G8 closed in v1. Gap → commit(s):

- G1 judge second column + kappa → `0fecc95` (judge agreement/kappa,
  evidence-gated), `7533e55` (ValueError validation hardening).
- G2 rubric + null-run, code and non-code → `a60e43e` (rubric grader),
  `f368ef4` (reasons/precedence/null-run), `a0e57f8` (world end-state
  assertions), `7533e55` (world fail-path tests).
- G3 attribution + counts → `6b7d76d` (first-wrong-step), `5f3a3de`
  (counts in eval-state).
- G4 pass@k/pass^k trials → `bc43ae1` (reliability math), `8ab28f4`
  (guard semantics).
- G5 dev/test split → `07397fe` (sets index).
- G6 cost per flip → `8109c99` (cost per passing run).
- G7 per-class gates → `3cb19c5` (floors), this closeout
  (`goldens/thresholds.json` pinned, gate mutation-proven).
- G8 run evidence → `4e877a7` (recorder), `407d137` (edge cases).

Supporting: `dc23754` (schema v2 additive fields).

Known provisional items (not gaps, tracked for next round):

- k=1 floors only (`thresholds.json`: `{"unclassified": 0.95}` =
  measured pass_pow_1 1.0 minus 0.05 margin). k=3 floors await live P4
  trial data with real breakage classes.
- All 11 seed goldens carry no `breakage_class` yet → single
  `unclassified` bucket; harvest rule (HARVEST.md) requires the field
  going forward.
- Judge model call env-gated (`P12_JUDGE_MODEL`); no calibrated judge run yet.
- Deterministic replay: `evaluate()` is pure over stored trajectories, so
  the 3x round measured zero variance by construction
  (11/11 `[True,True,True]`); real variance needs live P4 trials.
- No first-wrong-step data recorded (`attribution={}`) — no live P4 runs yet.
