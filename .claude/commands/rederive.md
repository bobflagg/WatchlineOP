---
description: Re-derive one question's test fixtures after a database or BOR release change (argument: question number, for example 16)
argument-hint: <question number>
---

Re-derive the test fixtures for question **q$ARGUMENTS** against the current `watchline` database and pinned BOR release. Work on this question only: do not rely on, or ask about, results from other questions.

## Context to read first (and nothing else)

- `CLAUDE.md` (Lessons: Fixtures, Privacy, Order) and `data/README.md` ("Current database").
- `specs/questions/q$ARGUMENTS.md` (zero-pad to two digits) for what the question asks.
- `tests/q$ARGUMENTS_*/` (for example `tests/q16_1/`): `check_*.py`, `fixtures*.yaml`, `expected.sql`, `lookup*.cypher`.
- Do not read other questions' tests unless a fixture here names them.

## Process

1. **Ask the user to run the checks.** Show exactly: `make test K=q$ARGUMENTS_` and ask for the output. Do not run `make test`, `make graph`, loaders or `make rebuild` yourself. If the question's tests do not exist, say so and stop.
2. **Sort each failure** from the pasted output into one of:
   - *Stale value* (a count, date, id, total or group id changed): re-derive it.
   - *Vanished sample* (a lot, BIN, registration or document no longer exists, or no longer shows the case it was chosen for): find a replacement that shows the same case.
   - *Real problem* (the graph disagrees with the source, a loader or schema issue): do not patch the fixture. Report it.
3. **Re-derive from the source, never by copying from a failure message when a query is cheap.** Use a read-only Python script in the scratchpad that loads `.env` (never print or read credentials, never use `.env` contents). The Postgres and Neo4j MCP servers may point at an older database: confirm `current_database()` is `watchline` or use a script. Reuse the check's own SQL and the helpers in `tests/bor_support.py` and `src/watchline/bor_release.py`.
4. **Fixtures hold chosen examples, not totals.**
   - Remove stored whole-database totals (counts of lots, documents, violations, edges, and so on) from fixtures, and remove the check lines that compare them with a fixture. Keep every check that compares the graph with the source or the release.
   - If a total cannot be derived cheaply, keep it with a comment saying how to confirm it.
   - Keep each sample's note and intent. Prefer properties that hold across snapshots (for example, "in a Louvain community") over fixed ids when the check allows it.
   - After deleting check lines, scan for variables the later code still uses (a removed definition caused a `NameError` before).
5. **Privacy.** Never print or store person names in fixtures, notes, logs or results. Use the entity or role ("a person, name not repeated"), or a SHA-256 digest where a check must compare a name. Corporate and entity names are fine.
6. **Update headers and comments** that cite the old baseline, old BOR run id (`2026-05-29-869bd299`) or old counts. Cite `watchline` (data through 2026-10-30), BOR run `2026-10-30-d416292c`, re-derived on today's date. Never write "provisional".
7. **Syntax-check without running the tests:** `python3 -c "import ast; ast.parse(open(PATH).read())"` for each edited check and `yaml.safe_load` for each edited fixture.
8. **Hand back to the user** with: the command to rerun (`make test K=q$ARGUMENTS_`), a short list of what changed and why (stale values, replaced samples, removed totals), and anything unresolved. Keep it brief: short bullets, no walls of text.
9. **After the user pastes a passing run**, commit only that question's files and push:
   `git add tests/q$ARGUMENTS_*` then a commit with the message `Re-derive Q$ARGUMENTS fixtures on the watchline database and 2026-10-30 BOR release` ending with the attribution line from the session, then `git push`. If the run still fails, return to step 2.
10. **Finish** by naming the next question to run (`/rederive <next>`).

## Rules

- The user runs every test, loader and rebuild. You run only read-only scripts and offline checks.
- The test runner stops with one message if the database or BOR pin differs from `tests/snapshot.yaml`. If you see it, tell the user to run `make snapshot` only after the fixtures match the database; do not bypass the gate.
- Do not edit loaders, shapes, vocabulary or ontology files in this command. If a check fails for a reason outside the fixtures, report it.
- If a question's tests already pass, say so and stop; there is nothing to commit.
