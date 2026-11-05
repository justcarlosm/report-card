# P2 Synthesis Round Implementation Plan: frozen replay + Answer section, A/B graded

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** P2 reports become answers: a frozen doc-set replay harness separates pipeline determinism from search drift, then a new extractive Answer section (top scoring docs, longer excerpts, conflict callouts) is measured A/B against the frozen docs and graded by P12 plus human plus Luna.

**Architecture:** No retrieval/grade changes. Harness replays `grade → detect → synthesize` over archived doc sets (retrieval runs once at capture through the public `retrieve(q, live=True)` path, byte-archived with query lists). Replay rows carry a `retrieve` step flagged `frozen: true` (retrieval happened at capture; the row is honest about reuse). Synthesis v1 adds `## Answer` (top-3 scoring docs, 500-char excerpts) + `## Open conflicts` (detect() outputs or none-detected) while Evidence/Citations/flip stay exactly as the cite-filter round left them. A/B = baseline template rows vs v1 rows over identical frozen docs; P12 grades both; Luna re-reads v1 rows post-gate (inline model override, max 6 calls).

**Tech Stack:** Python >=3.12, pytest 8, live Exa via p2 `.env` (sourced explicitly, values never printed).

**Working directories:** p2 tasks in `/home/cmr/dev/ai-eng/p2-research` (37 baseline); P12 tasks in `/home/cmr/dev/ai-eng/p12-eval` (135+1 baseline).

**Verify baselines first:** both suites green before Task 1 / Task 3 respectively.

**Execution status:** (appended at closeout with task → commit-hash record)

- Task 1 (p12): `f3e4ae4` — fixtures (12 docs x3, Exa, 9 sequences)
  + `replay_p2.py` + determinism test (double-run identical).
  Suite 137+1.
- Task 3 (p12, before Task 2 per plan): `36aecf3` — baseline
  `p2-fb-*` (template code, 0.005/0.002/0.002s, all frozen:true),
  n=3 rubric-pass.
- Task 2 (p2): `3a84512` — Answer (top-3, 500-char word-cut) +
  Open conflicts (`none detected`); Evidence/Citations/flip
  byte-stable, no pinned-string updates. Suite 46.
- Task 3b (p12): `5aa0275` — v1 `p2-v1-*` + A/B (junk 0/0, Answer
  absent→present, deltas +1799/+1741/+1888, flipped all) + 3
  drafts (q1 pass / q2 fail / q3 borderline-pass). Suite 137+1.
- Task 3b follow-up: `95367c7` — draft sources normalized to
  draft-unconfirmed.
- Task 4 (controller): Carlos 2026-11-05 CONFIRMED all 3 as drafted.
- Task 5 (p12): `4b0f270` — labels confirmed (27 total, 24 older
  untouched) + Luna burst file (3 judge-errors, retained);
  `9a2624e` — Luna rerun (false x3, vs-code 0.0, vs-human 0.333,
  moved-needle no x3; 3 calls, 0 retries).
- Task 6 (closeout): p2 `0236637` (README one-liner); p12
  `3570a42` (README + trials/README). Uncommitted: overview §13,
  changelog `2026-11-05-p2-synthesis.md`, this block.
- Corrections carried: round-2 ran FOUR q1 Luna-false runs (r1 +
  fresh1-3) — committed "both q1 runs" phrasing superseded; labels
  27/24; q3 borderline per overstatement correction (tools/list +
  tools/call ARE in Evidence).
- Banked hardening (NOT implemented): harness absolute p2 sys.path
  → env-var-with-fallback (p12); determinism test q1-only →
  parametrize q2/q3 (p12); empty-Answer fallback line (p2);
  Evidence None-grade alignment with Answer filter (p2).
- Closeout suites: p2 46 passed, p12 137 passed + 1 skipped; both
  master, clean.

---

## Context and assumptions (verified 2026-11-05, controller recon)

- P2 is fully deterministic given identical docs (no randomness, no LLM in `src/`; verified by grep 2026-11-04). All run-to-run variance enters through live retrieval. Frozen replay therefore proves determinism and gives a clean A/B bed.
- Question set fixed: exact texts/ids from p12 `goldens/p2-questions.jsonl` (q1/q2/q3). Capture uses the same queries `research()` builds: `[question] + hops[:max_hops-1]` via public `intake`, `plan_hops`, `retrieve` (see p2 `loop.py` lines 14-31; read them, do not reimplement the logic differently).
- Live docs carry `text` (Exa full text / Tavily extract, up to 4000 chars/doc); 500-char excerpts are safe.
- `detect()` currently finds nothing on these questions (zero contradict steps everywhere); the Open-conflicts section will usually say none-detected, and that honest output is fine.
- Luna model override pattern: `P12_JUDGE_MODEL=openai/gpt-6-luna` inline, base URL + key from p12 `.env` (OpenRouter-authorized per human 2026-11-04). `.env` never modified.
- Caps: Task 1 max 12 retrieval sequences (3 questions × ≤4 queries); Task 5 max 6 Luna calls. Exa primary, cache irrelevant (capture bypasses cache by calling retrieve directly... note: `retrieve(q, live=True)` routes to `live_retrieve`, which checks the query cache; capture runs each query once so cache is cold, but record cache state honestly; re-capture would hit cache — the fixtures are the frozen record regardless).
- Skill: `agent-evals` (fixed task set, determinism proven by double-run diff, honest frozen flags, judge second column, N + counting unit).

## Proposed approach

Freeze first (fixtures + determinism proof, red-green), then synthesis v1 TDD in p2, then A/B replay with grading + drafts, then human gate, then Luna re-read on confirmed v1 rows, then closeout.

---

### Task 1: Frozen fixtures + replay determinism test (p12-eval, live capture via p2)

**Objective:** Three archived doc sets plus a green determinism proof.

**Files:**
- Create: `trials/fixtures/frozen-docs-q1.json`, `...-q2.json`, `...-q3.json` (each: `{question_id, question, captured_at, queries: [...], docs: [...]}` with FULL doc dicts as retrieved)
- Create: `trials/replay_p2.py` (throwaway? No: durable harness, committed. Loads a fixture, runs grade→detect→synthesize, emits a trial row with retrieve steps flagged `frozen: true`, full report incl. current template sections)
- Create: `tests/test_frozen_replay.py` (determinism: replay same fixture twice in-process, rows identical ignoring seconds/at; row carries frozen retrieve steps + report)
- Test: `uv run --group dev pytest tests/test_frozen_replay.py -q`

**Steps:**

1. Boolean credential pre-check on p2 `.env` (values never printed); absent → STOP, BLOCKED.
2. Write the test FIRST (fixtures absent → FAIL, missing-file behavior).
3. Scratch capture (never commit): for each question, `intake` → `plan_hops` → `retrieve(q, live=True)` per query ([question] + hops, same as loop), dedupe same as loop, archive full doc dicts + query list + timestamp. Run from p2-research with `P2_SEARCH_PRIMARY=exa PYTHONPATH=src`. Cap 12 retrieval sequences total. On transient failure: retry once, then record the fixture with the error noted and STOP (do not archive partial doc sets as complete; a partial fixture poisons every replay).
4. Write `trials/replay_p2.py`: pure path grade→detect→synthesize over fixture docs (import from installed p2? p2 is src-layout, not installed: use `sys.path` insert to `/home/cmr/dev/ai-eng/p2-research/src`, documented in-file; do NOT copy p2 code into p12). Row shape = round-3 rows + `report` + provenance `{mode: frozen-replay, fixture: <name>, pipeline: <template|synth-v1>}` + retrieve steps `{"kind": "retrieve", "query": q, "doc_ids": [...], "frozen": true}` + a `synthesize` step. Grade the row with the P2 spec inside the test only (not in the harness; harness emits, tests/consumers grade).
5. Run the determinism test green. Full suite green (expect 136+1... report exact count).
6. Master check (else STOP). Commit explicit paths: `git add trials/fixtures/frozen-docs-q*.json trials/replay_p2.py tests/test_frozen_replay.py` with message `data(p12): frozen P2 doc sets + replay determinism proof`, body carrying per-fixture doc counts + query lists + the double-run diff result.

---

### Task 2: Synthesis v1 Answer section (p2-research, TDD)

**Objective:** Template emits `## Answer` + `## Open conflicts`; everything else byte-stable.

**Files:**
- Modify: `src/p2_research/synthesize.py`
- Modify: `tests/test_cite_filter.py` or new `tests/test_answer.py` (new file preferred; cite-filter file stays about citations)
- Test: full p2 suite green (37 baseline + new)

**Steps:**

1. Test-first (write, FAIL, implement, PASS):
   - Answer lists top-3 scoring docs by grade (ties → doc order), each with 500-char excerpt + `[id]` citation; docs scoring 0 excluded from Answer (consistent with Citations bar).
   - Open conflicts lists each `detect()` output as `topic + pair + winner + rule`, or the literal line `none detected` when empty.
   - Evidence/Citations/flip behavior unchanged (existing 37 tests must pass unmodified; if any breaks, the change is wrong, not the test... unless the test pinned exact full-report strings, in which case update the pinned string minimally and record why).
   - Excerpt truncation at 500 chars never splits mid-word? (nice-to-have: cut at last space before 500; test it; cheap).
2. Implement minimally. No retrieve/grade/loop/flip changes. No threshold changes. No LLM, stdlib only.
3. Full suite green. Master check. Commit explicit paths with message `feat(p2): extractive Answer section with conflict callouts`, body noting excerpt length, top-3 rule, and any pinned-string updates.

---

### Task 3: A/B replay + grading + drafts (p12-eval)

**Objective:** Baseline vs v1 rows over identical frozen docs, graded, recorded, draft-labeled.

**Files:**
- Create: `trials/p2-frozen-baseline.jsonl` (3 rows, pipeline `template`, via `replay_p2.py` on current... note: Task 2 already landed, so the harness runs v1 code. Baseline template rows must come from the PRE-v1 template. Two options, pick (a): (a) `git stash`-free approach — check out `synthesize.py` at the pre-Task-2 commit into a scratch copy? Fragile. (b) Better: Task 3 runs BEFORE Task 2. REORDER: this task executes after Task 1 and before Task 2 (controller dispatches out of doc order; plan records the dependency explicitly). Baseline rows archived first from template code, then Task 2 lands v1, then Task 3b (below) replays v1.
- So Task 3: run `replay_p2.py` over the 3 fixtures with template code → `trials/p2-frozen-baseline.jsonl` (ids `p2-fb-<qid>`, provenance pipeline `template`), grade_round P2 spec, record_run, NO labels yet (labels go on v1 rows; baseline rows get(code-only grades). Commit explicit paths.

**Task 3b (same dispatch wave position, after Task 2 lands):** replay v1 → `trials/p2-frozen-v1.jsonl` (ids `p2-v1-<qid>`, pipeline `synth-v1`), grade_round both corpora + print A/B comparison (junk-cited both — expect 0 both post-filter; answer-section presence; excerpt lengths; conflict lines), record_run, append 3 DRAFT labels for v1 rows (draft-unconfirmed; read the answers and judge honestly whether each answers its question), commit explicit paths. Baseline file untouched.

**Depends on:** Task 1 fixtures (Task 3), Task 2 v1 code (Task 3b only).

---

### Task 4: HUMAN GATE (controller, not a subagent)

Controller presents v1 answers + A/B diff to Carlos; Carlos rules pass/fail per row; closeout records. No dispatch. (A/B code grades need no ruling; only v1 labels do.)

---

### Task 5: Luna re-read of confirmed v1 rows (max 3 calls... note: only 3 v1 rows exist, one per question; reliability legs stay live-only. Cap 3.)

**Objective:** Does the judge that failed evidence-lists pass answers? Runs ONLY on Task 4-confirmed labels (ruling pasted by controller).

**Files:**
- Create: `trials/judge_luna_v1_*.json`
- Test: `test_judge_live.py` unaffected

**Steps:** Same evidence shape as round-2 Luna (trail + {verdict, flipped, report} + question spec + P2 criterion wording), inline Luna override, `.env` untouched. Record per-sample bools + reasons, vs-code/vs-human pairs, comparison to round-2 Luna 0/6 (moved needle on same questions: yes/no per question), explicit non-conclusion, pin nothing. Suite green, master check, explicit-paths commit `docs(p12): Luna re-read of v1 answers (report only)`.

**Depends on:** Task 4 ruling in implementer context.

---

### Task 6: Closeout (both repos)

**Files (p2 commit):** README one-liner on the Answer section if README describes synthesis (check, else skip with reason).
**Files (p12 commit):** README A/B section + trials/README (fixtures provenance, replay determinism, A/B numbers, Luna re-read, ruling).
**Uncommitted-by-design:** overview section 13, changelog `2026-11-05-p2-synthesis.md`, this plan's execution-status block.
Numbers from committed outputs only, N + units, no calibration claims. Both suites green, both master.

---

## Anti-patterns for this round

- Capturing fixtures through a reimplementation of loop retrieval (use the public functions; drift here poisons everything downstream).
- Letting v1 touch Evidence/Citations/flip (A/B must isolate the Answer section; any diff outside it confounds the comparison — the determinism test plus existing suite enforce this).
- Running Task 3b before Task 2 lands (baseline must be template code; controller enforces order).
- Judging on draft labels (Task 5 needs the Task 4 ruling in context).
- New questions mid-round (same 3, exact text).
