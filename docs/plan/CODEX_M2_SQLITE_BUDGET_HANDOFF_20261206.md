# M2 — SQLite budget settlement serialization

Source baseline: `ceb3d3c13995ffb089dad22aa5d0610c88797630`. Production source commit: `dabc96ec49fae9000f570535a0737b48efb0a0bd`.

## Reported defect

[Codex PR #117](https://github.com/ehsanasadi72/agentic-company/pull/117) reports an intermittent SQLite `BUDGET_CHANGED` during losing-worker stop settlement in `test_parallel_bundle_runs_cannot_double_spend_the_remaining_grant`. The exhausted tool grant was correctly rejected; the subsequent budget compare-and-swap failed. The restricted PostgreSQL case passed. The report does not establish a double charge.

## Changelog

- Centralize the locked budget snapshot used by reservation and settlement. On SQLite, acquire the writer lock with a scoped no-op UPDATE before reading current counters and version. Retain the lock for the caller's transaction; do not increment the version or charge for the lock itself.
- Use the same Workspace budget fence before Run and Turn reads in finalization, safe stop settlement, dispatch claim, pre-send release and queued cancellation. Serialize SQLite stop intent against terminal persistence.
- Refresh the selected Run/Turn at terminal boundaries. Keep the existing guarded version update, exact reservation identity and unit, settled replay comparison, and atomic Run/Turn and budget transaction.
- Preserve PostgreSQL's row locks and lock ordering. Never retry a provider request or release an unknown outcome to work around storage contention. A SQLite busy or stale-snapshot error must roll back, not reuse cached counters.

No schema migration, new privilege or provider access. The fix targets the reproduced stale-budget-version race under ordinary file-backed SQLite transaction behavior, not arbitrary database outages. Do not mark the cards accepted from source review.

## Codex validation

Integrate the latest develop and preserve PR #112, #116 and #117 evidence. Execute the reported regression on both actual file-backed SQLite (independent sessions) and restricted PostgreSQL. Repeat the race sufficiently to expose the prior intermittent failure, and report actual iteration counts. Verify persisted state, not only returned outcomes.

- One remaining shared-grant allowance produces exactly one valid receipt and one charge of grant usage; the losing worker settles only its recorded provider usage. Both terminal Run/Turn states and both reservation states are consistent. Workspace reserved/spent and version match the exact committed charges; no duplicate, stranded or negative reservation.
- Cover concurrent terminal settlement and exact replay, conflicting settlement amount, queued cancel vs claim, safe stop vs completion, proved-unsent call, unknown outcome retaining its reservation, insufficient balance, stale/changed Project binding, and transactional rollback after an injected failure. Exercise USD and Codex-credit ledgers and Project-scoped counters where applicable.
- Verify unchanged PostgreSQL restricted role behavior and absence of an outbound retry. Include lock/busy rollback behavior; report remaining defects or availability limits.
- Run the card-required unit, scope and PostgreSQL gates and exact combined-tree regression. Record the candidate SHA/tree, command, actual pass/failure/skip counts, artifacts and criteria mapping in Git.

No test source, runtime test, build, deployment or new acceptance performed by the source owner. Shared ledger and README/CHANGELOG reconciliation belong to the parallel Codex validation; the scope remains RUN-02/RUN-03 and related safe terminal boundaries. No new completion count is claimed.
