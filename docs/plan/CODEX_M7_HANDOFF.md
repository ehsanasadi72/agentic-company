# Codex M7 handoff

Source integration: PR #83 (migration 0129) and PR #84 (migration 0130). Verify on the exact merged develop SHA; record actual commands, result, artifact and source binding in the canonical ledgers. Development owner ran no tests, builds, deployments, or acceptance.

## Required verification

- Validate both plan ledgers and exact migration upgrade/downgrade guards against supported SQLite and PostgreSQL. Verify immutable table permissions and API-only writes for suites, evaluation receipts, proposals and decisions.
- Exercise independent suite and candidate review, revision pin/replay, mandatory selection, deterministic synthetic cohort, scope and dependency drift, stopped/revoked suite, missing or failed required checks, exact native merge/release enforcement and default legacy compatibility. Confirm no provider calls, external effects or runtime activation from comparison.
- Verify native memory create/revision/forget compatibility, including archived forget. Check exact settled response provenance, current reference and tool grants, Project and synthetic rejection, wrong owner, offsets and Unicode, duplicate proposal, source drift, explicit sharing, expiry, decision replay/conflict, atomic rollback, and forgotten-record replay. Confirm cyclic or stale source provenance fails closed.
- Verify Memory Studio visibility, expired/unavailable exclusion, exact relationship basis, graph limits, revision pagination/diff, and denial across workspace boundaries.
- Browser: verify reply staging, owner review, rejection/correction, sharing consent, memory refresh/forget and timeline, loading/error/session invalidation, and no fabricated acceptance.
- Source coverage is 8/12 (66.7%), not completion. CTX-02, CTX-04, E-CI-05 and E-GATE-04 remain open; current eight cards also have broader gaps. Real model/functional/runtime evaluation, general skill evaluation, live canary/rollback, model-authored memory extraction, configuration improvement and accepted evidence remain open. No acceptance gate may be marked done without applicable evidence.

### Follow-up #87

Verify CTX-04 versioned suite pins and 0132 upgrade/guarded downgrade; preserve legacy visual results, run actual matched tool-free baseline/candidate evaluations using an independently configured Agent, confirm all required writing/research cases, reject stale source/suite, incomparable settings/bounds, duplicate JSON and non-improvement. Record held-out cases and actual evidence; no quality/activation proof from source alone. Latest source coverage 9/12.

### Follow-up #88

Verify CTX-02 migration 0133 and SELECT-only worker grants; exact owner/cutoff/source and bounded extraction, retained canonical/recent messages, stale/unknown/unauthorized prefix denial, immutable request replay, exact quote and actual worker send using the rebuilt compacted transcript; check ordinary unselected history remains unchanged, and browser preview/confirm and invalidation. Model-produced summarization and broader scope remain open. Latest coverage 10/12.

## PR #89 — native evaluated improvement change

Codex: verify migration 0134 and runtime role grants, exact source/candidate/suite comparison and review digest, clean branch and protected-head generation races, replay and transaction rollback, immutable provenance, alternate-branch bypass rejection, independent native evaluation/review and current protected-tree activation fencing, legacy comparisons, UI permissions and staging confirmation. Run applicable unit, integration, browser, migration and build checks; retain exact receipts. No acceptance or deployment is claimed.

### Shared native Run-link correction — PR #91

The link owner now supports the exact reviewed compacted transcript rather than enforcing the raw-history bound on compacted turns; the existing provenance row is flushed before the clean-session link fence, within the same transaction. Codex: verify admission rollback, exact config pin persistence, ordinary and compacted-history link/replay, and actual pre-send reconstruction. No test/build/deploy by development owner.
