# Codex Handoff — M0/M1/M2 implementation acceptance

Implementation branch: `feat/m2-run-04-native-decisions`
PR: [#54](https://github.com/ehsanasadi72/agentic-company/pull/54)
Base: `develop`
Implementation checkpoint at handoff: `95340a16348d50db5461f6fe53ae9d9ef1984c31`

## Ownership

The implementation owner performs code changes, architecture, Git, branch management, documentation and merges. Codex owns tests, builds, browser acceptance, database/migration validation and deployment. This handoff is not a request to change product code unless a failing acceptance check identifies a concrete defect.

## RUN-04 — Typed native decisions

- Validate migration 0108 on SQLite and PostgreSQL; verify upgrade and downgrade.
- Test strict version-1 final and input-required envelopes, duplicate JSON keys, malformed/unknown fields, bounds, credential-like fields, repeat limits and idempotent finalization.
- Verify final output references are resolved only from the current conversation's authorized Work Outputs and exact content hashes; missing/revoked/cross-workspace references must be withheld.
- Verify input-required turns remain visible as a saved waiting reason.
- Verify reference-grounded responses and ordinary text compatibility.
- Verify model-worker SELECT/INSERT only and UPDATE/DELETE denied on `native_decisions`.
- Report the remaining task/task-version linkage gap; do not fabricate it.

## RUN-05 — Safe-boundary pause/cancel

- Validate migration 0109 and the paused Run-state constraint on SQLite/PostgreSQL.
- Test queued claim vs pause/cancel races under PostgreSQL locking.
- Test stop requested during an in-flight provider call: final response may complete; ambiguous send must remain unknown.
- Test stop before native tool execution and between tool result and next provider-call fence.
- Test worker restart/recovery with pause/cancel intent and recorded/not-sent/unknown call states.
- Verify known usage settles once, unknown reservations remain reconcilable, and paused/cancelled turns do not masquerade as completed assistant responses.
- Verify authorized pause/cancel routes and responsive UI state.

## M0/M1 acceptance

- Run the exact plan/docs gates and existing API-unit/API-scope/browser/visual gates recorded in `docs/plan/IMPLEMENTATION_STATUS.md`, `docs/acceptance/gate-00.md`, and the M1 acceptance docs.
- Use identical fixtures at 1366x768 and 390/320px, both themes, keyboard paths, archived/role states and populated/failure views.
- M0/M1 coding is reported complete in the implementation ledger; acceptance must still be backed by exact-head evidence.

## Required reporting

For each command, record exact commit SHA, command, environment, test count, passed/failed/skipped counts and artifact/evidence references. For DB gates, record engine/version, migration head and role privilege assertions. Do not mark any card Done based only on source inspection. Do not deploy unless the owner explicitly requests deployment.
