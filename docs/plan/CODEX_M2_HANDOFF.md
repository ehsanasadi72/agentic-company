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


## RUN-06 — Resume acceptance

- Validate migration 0110 upgrade/downgrade on SQLite and PostgreSQL, including dependent SQLite views and the scoped self-FK.
- Test pause before first call, after a completed read, after a pending tool proposal, and after a provider call is proven not sent. Verify a trailing `not_sent` call is resumable and an `unknown` send is not.
- Verify exact call ordering, usage-step/token parity, deterministic tool receipt keys, result hashes, context manifest hashes and parent checkpoint hash.
- Test resume creates a new reservation/Run, does not overwrite the paused parent, links only the same conversation turn, and rejects duplicate/stale/cross-workspace resume intents.
- Test current grant versions, expiry, revocation, project membership, selected references, attachments, skills, profile, price/capacity, reservation, and model-call limits. Any changed pin must fail closed with `RESUME_REVIEW_REQUIRED`.
- Test worker restart and concurrent pause/resume/claim on PostgreSQL; verify no duplicate provider/tool execution.

## RUN-07 — Model preset acceptance

- Validate migration 0111 and profile capability defaults on SQLite/PostgreSQL.
- Configure per-agent economy/balanced/vision/tool_use/structured_output presets only against enabled profiles and current enabled connections.
- Verify vision/tool/structured-output presets reject profiles without the corresponding operator-declared capability; disabled or stale profile/connection/preset versions must never silently fall back.
- Verify readiness returns an actionable blocker, the start request must echo the quoted preset version, and a preset change invalidates the quote.
- Verify selected profile, preset key/version, capability snapshot, price revision, capacity revision and currency are pinned through preparation and dispatch. A profile switch after claim must be rejected.
- Verify the provider-reported model identity matches the configured model ID; mismatch remains withheld/unknown according to the existing egress contract.
- Confirm the economy preset uses only its explicitly mapped enabled compatible profile and confirmed price/capacity; do not scrape live prices or alter full-context token accounting.
