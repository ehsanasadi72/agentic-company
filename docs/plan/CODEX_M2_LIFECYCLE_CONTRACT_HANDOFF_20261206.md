# M2/M5 lifecycle reconciliation and UTC replay

Integration baseline: `39a607a57854a7a399ca3516ba3868d982c51a4d`. PR #112's continuation scope changes and the parallel M2 lifecycle implementation (PR #125) are already merged. The parallel implementations were reviewed for overlap rather than overwritten. The canonical #120/#121/#124 repairs and their validation assignment remain in [the native lifecycle handoff](CODEX_M2_NATIVE_LIFECYCLE_HANDOFF_20261206.md).

## Additional production changes retained in this integration

- M2 / RUN-02: ordinary start replay checks the exact stored price and capacity revision numbers as well as the existing quote, model, context and reservation checks. Common priced and unpriced model preparation acquires the Workspace budget fence before request-key lookup, including callers outside ordinary conversation admission. Preserve the existing narrow unique-conflict handling.
- M2 / RUN-05–RUN-06: the parallel release guard remains canonical. A queued continuation must also be at its initial generation before any generic or explicit never-sent cancellation releases its reservation.
- M2 / A-03: approval must still have the exact previously approved parent contract revision (or no parent for first approval). Existing unstarted Tasks must carry precisely the prior contract pins, not a stale or unrelated revision, before they can be bound to the reviewed successor. Preserve the parallel typed and legacy graph/coverage checks.
- M5 / E-VER-05: normalize configuration commit and ref-event timestamps to UTC before response serialization so SQLite's reloaded naive UTC representation and PostgreSQL's aware representation replay consistently. No persisted identity/hash change.

Original development commits: `ce35344032428cbd5ef0e65b1ec8ea1497fbf69d`, `c7b6c22ca36a8c0531bdb9ca47a428053e728ae1`, `b97188e30cab0c333f4caa5f163dd2247e5e5788`. Their overlapping M2 implementation is superseded by the already merged canonical fixes; the additional guards and UTC fix are retained in this merge. No migration or database-role expansion.

## Codex validation

Integrate the latest develop before executing the existing #123 and #117 regressions. Use the actual merged candidate; do not assume either parallel source-only patch passes.

1. Complete the linked M2 native lifecycle handoff on file-backed SQLite and actual restricted PostgreSQL. Repeat concurrent first admission, verified no-send pause, invalid checkpoint release, stale document attachment and exact legacy/typed contract binding. Preserve parent receipt, exact budget and unknown-outcome invariants.
2. Add mismatched historical price/capacity revision replay cases. Compare exact valid retry, conflicting body, direct common priced/unpriced preparation races, and both reservation units. Include caller lock ordering and independent DB sessions.
3. Reject an unclaimed child with a contradictory generation; no generic cancellation can free that reservation. Reject a stale parent contract or mismatched prior Task pins without changing the existing Task/contract state. Verify valid first approval and supersession preserve current Task identity.
4. E-VER-05: compare exact JSON timestamps on new/ref replay/history in SQLite and PostgreSQL; preserve one head movement and exact commit/tree hash, exercise conflicting concurrent requests and restore/reload.

Record exact integrated SHA/tree, cases, actual executed counts, failures/skips, commands, role and artifacts in Git. Shared ledgers/README/CHANGELOG remain coordinated with the active Codex evidence branch. No tests, builds, migration, deployment, provider requests or new acceptance performed by the source owner. Do not close #120/#121/#124 or mark E-VER-05 accepted until verified. Remaining native Task admission, Task/version binding on input/resume, typed parent model consumption, native resource/authority scheduling and other milestone source gaps are not claimed complete.

## Lifecycle validation follow-up

The combined checkout passed direct priced/unpriced request-key races, replay revision denial, contradictory-generation cancellation and exact repository UTC replay on both engines. Broader E-VER-05 acceptance depends on E-VER-03; additional contract supersession coverage remains open. [Current test and acceptance evidence](../acceptance/native-lifecycle-20261206.md).
