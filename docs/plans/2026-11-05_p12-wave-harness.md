# P12 Wave-Harness Plan: capture + replay follow-up pipelines on frozen docs

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Frozen determinism for the follow-up pipeline: one live capture archives initial plus follow-up docs, replay reproduces rows byte-identically without network.

**Architecture:** New capture script (live, once) writes `fixtures/frozen-followup-q*.json` with per-doc `via_query` tags; `replay_p2.py` gains a `replay_wave()` function (old `replay_fixture` byte-untouched) that restores tags, emits initial + `followup:true` frozen retrieve steps, and runs grade→detect→synthesize; determinism test double-runs the new fixtures. Grading, ruling, and Luna belong to the NEXT round, explicitly not this one.

**Tech Stack:** Python >=3.12, pytest 8, live Exa via p2 `.env` for Task 1 only (sourced explicitly, values never printed).

**Working directory:** `/home/cmr/dev/ai-eng/p12-eval` (baseline: 137 passed + 1 skipped; verify exact head before Task 1). P2 repo read-only (harness imports its `src/`; never commit there from this plan).

**Verify baseline first:** `uv run --group dev pytest -q` green before Task 1.

**Execution status:**

| Task | Commit | Result |
|------|--------|--------|
| Plan | `2674d1a` | Plan as written (this file). |
| Task 1 (capture + fixtures) | `47b605a` | `capture_followups.py` + 3 fixtures (q1 5 docs/2 queries, q2 8/3, q3 8/2; 3+4 live searches, P2 `bbfec23`, P2_EXTRACT=1). |
| Task 2 (replay_wave + determinism) | `dd15f50` | `replay_wave()` additive-only (`replay_fixture` untouched); `test_wave_replay.py` 2 passed. |
| Task 3 (closeout) | (this commit) | README wave-harness section; docstring micro-fix (`replay_wave`: followup derived by value `q != question`, not position — doc-only, no behavior change); suite 139 passed + 1 skipped; P2 clean at `bbfec23`. |

- Suite progression: baseline 137+1 → 139+1 (Task 2 added `test_wave_replay.py`, 2 tests; Task 3 adds none).
- NO GRADING PERFORMED in this round: no `grade_round`, no `record_run`, no rows archived, eval-state untouched. Grade Round on the wave rows (ids `p2-ff-<qid>`, pipeline `followup-frozen`) belongs to the next round.

---

## Context and assumptions (verified 2026-11-05, controller recon)

- Current harness (`trials/replay_p2.py::replay_fixture`) replays grade→detect→synthesize over archived docs with frozen retrieve steps per fixture query; it never calls retrieval and knows nothing of `via_query`, so it cannot reproduce follow-up rows (proven by the regrade limit debate 2026-11-05).
- Current P2 pipeline (p2 master, post followup-rank closeout): question-only initial retrieve + curated focused follow-ups from `goldens/followups.jsonl` (replace-semantics, cap 2) + gap wave fallback + `via_query` tags (follow-up overwrites initial) + per-doc delta-anchored excerpts + follow-up-first Answer ranking on ties. Capture must reproduce the loop's retrieval sequence through PUBLIC p2 functions (`intake`, `retrieve`, `followups.for_question`), never a reimplementation — drift here poisons every replay.
- New fixture shape (extends the frozen-docs shape, additive only): `{question_id, question, captured_at, queries: [...], query_doc_ids: {...}, docs: [...]}` where `queries` = `[question] + fired_followups` in fire order and each doc carries `via_query` per the loop's overwrite rule. Fixture docs are FULL dicts as retrieved (with enrichment as configured at capture — record P2_EXTRACT setting in the commit body).
- New rows (next round) will carry pipeline `followup-frozen` and ids `p2-ff-<qid>`; this plan only proves the rows reproduce, it does not grade or label them.
- Determinism scope: replay is pure given identical fixtures (P2 has no randomness, no LLM in `src/` — verified by grep in prior rounds). Double-run diff ignoring seconds/at, same as `test_frozen_replay.py`.
- Caps: Task 1 max 3 initial + 6 follow-up live searches + configured enrichment, `P2_CACHE=0` (force honest fresh capture; cache hits from today's evidence runs would re-archive today's docs silently — the commit must be able to claim fresh bytes). Retry once on transient failure, then STOP with the error noted; partial fixtures are never archived as complete.
- P2 `.env` never modified; boolean key-presence pre-check only.

---

### Task 1: Follow-up capture + new fixtures (live, capped)

**Objective:** Three archived doc sets with follow-up docs and `via_query` tags.

**Files:**
- Create: `trials/capture_followups.py` (scratch-grade durable? Durable harness-adjacent script, COMMITTED — capture must be re-runnable and reviewable; same status as `replay_p2.py`)
- Create: `trials/fixtures/frozen-followup-q1.json`, `-q2.json`, `-q3.json`
- Test: none (live); proof is the fixture byte counts + query lists in the commit body

**Steps:**

1. Boolean credential pre-check on p2 `.env` (names only); EXA absent → STOP, BLOCKED. Verify P2 checkout head + clean (record the hash; replay fidelity depends on it).
2. Write `trials/capture_followups.py` FIRST, reviewed before running (controller binaries it? No — implementer writes it, spec reviewer checks it pre-run... pragmatic order: implementer writes script + fixture-capture dry-run on STUB? Live has no dry-run. Rule: script mirrors `loop.py` retrieval block line-for-line in structure (intake → plan_hops for the plan record → retrieve(question) → for_question → retrieve each ≤2 → dedupe with follow-up-overwrite tagging). Spec reviewer reads the script against `loop.py` BEFORE the live run is accepted — implementer: run the script only after self-reviewing the mirror, and paste the mirror-diff (script retrieval block vs loop retrieval block) into the commit body or report.
3. Run from p2-research with `P2_CACHE=0 P2_SEARCH_PRIMARY=exa PYTHONPATH=src` semantics (script sets `sys.path` to p2 src itself, like replay; env passed through). Cap 3+6 searches. On transient failure: retry once per query, then STOP with error noted and NO partial fixture committed.
4. Fixture content check before commit: each fixture has initial + ≥1 follow-up query recorded (q2 fires 2), every doc has non-empty text, every doc has `via_query` set, `query_doc_ids` covers all queries, no dictionary-cambridge shard junk (queries are full/focused sentences — assert zero single-word queries in the file).
5. Master check (else STOP). Commit explicit paths:
```bash
git add trials/capture_followups.py trials/fixtures/frozen-followup-q*.json
git commit -m "data(p12): follow-up capture fixtures + capture script" -m "Per-fixture doc counts + query lists + P2 head + P2_EXTRACT setting + mirror-diff note."
```

---

### Task 2: `replay_wave()` + determinism test (TDD)

**Objective:** Byte-identical replay of the new fixtures with follow-up-faithful rows; old harness untouched.

**Files:**
- Modify: `trials/replay_p2.py` (ADD `replay_wave(fixture_path, row_id, pipeline)`; `replay_fixture` and imports byte-untouched — verify by diff)
- Create: `tests/test_wave_replay.py` (determinism: replay same new fixture twice in-process, rows identical ignoring seconds/at; row carries initial + follow-up frozen retrieves + report; follow-up steps flagged `followup: true`)
- Test: `uv run --group dev pytest tests/test_wave_replay.py -q` then full suite

**Steps:**

1. Test-first: write the test (fixtures absent → FAIL with missing-file behavior... note Task 1 lands first, so fixtures exist; the FAIL comes from missing `replay_wave` — ImportError. State which red you got).
2. Implement `replay_wave`: load fixture (refuse `error`-marked fixtures like the old function), `intake` + `plan_hops` for the plan step (same as old), retrieve steps = one per fixture query in order with `frozen: true` + `followup: (query != question)` — derive follow-up-ness from position (first query is the initial question), NOT from re-running p2 logic; restore `via_query` tags onto docs (they're archived per-doc — just keep them, no recomputation); grade→detect→synthesize via the same imports; row shape = old rows + `report` + provenance `{mode: frozen-replay, fixture, pipeline}` + synthesize step. `flipped` computed identically.
3. Determinism green + full suite green (expect 137+1 plus new tests; report exact).
4. Master check. Commit explicit paths:
```bash
git add trials/replay_p2.py tests/test_wave_replay.py
git commit -m "data(p12): follow-up replay wave + determinism proof" -m "replay_fixture untouched (diff to prove); double-run identical ignoring seconds/at."
```

**Depends on:** Task 1 fixtures.

---

### Task 3: Closeout (docs + execution record)

**Files (p12 commit):** `trials/README.md` (capture provenance per fixture, replay contract, determinism result, explicit non-grading note pointing at the next round).
**Files (this plan):** fill Execution status below.
**Uncommitted-by-design:** overview line + changelog entry (controller, after the p12 commit lands).

**Steps:** numbers from committed outputs only; both suites green (p12 exact count; p2 verified clean/untouched); both master; explicit-paths commit; controller writes overview/changelog/plan-status.

---

## Anti-patterns for this round

- Reimplementing loop retrieval in the capture script (mirror public functions; the mirror-diff is reviewed).
- Letting capture run through cache (P2_CACHE=0; silent re-archival defeats the purpose).
- Recomputing `via_query` at replay (archive it, restore it — replay must not contain retrieval logic by another name).
- Touching `replay_fixture`, baseline/v1/followup fixtures, labels, or eval-state rows (new files only, until record... note: NO record_run in this round — ungraded rows are not runs; eval-state untouched).
- Grading, labeling, ruling, or judging anything in this round (next round owns all four).
- Exceeding 3+6 live searches (then BLOCKED).

## Out of scope (named, not built)

- Grade Round on the new rows + drafts + ruling + Luna re-read (next round, own plan — the wave-harness test is its pre-step).
- P2 code changes of any kind (read-only from here).
- Fixture refresh of the old frozen-docs bed (it stays the excerpt A/B bed).
