# M2 — exact continuation scope follow-up

Baseline: `c43fbe321d9cb126eba2954fce0b882a184301fa`. PRs #110 and #111 are merged; the accepted 22/171 ledger and all historical evidence remain unchanged. The two capacity/SQLite regressions already passed on both databases. This change addresses a separate source-review finding, not a newly reproduced runtime failure.

## Source boundary

Previously checkpoint validation could choose a relinked child by a scalar query and could take an explicit Project ID without resolving the original Turn at every boundary. Call-context inspection checked only the parent digest and basic Run identity, rather than the same complete continuation-authority contract used for admission/sends.

- Resolve the exact original Turn and require its request identity, current conversation owner and Agent. Refuse ambiguous child lineage and a different linked child. Revalidate actual Project scope and both parent/child executor bindings. Check the original and admitted native policy against the actual Turn and conversation principal.
- Reuse the same verification function for building a continuation packet and inspecting call-context evidence. Preserve the existing checkpoint payload bytes, hash scheme, consumed-grant reduction, pricing, receipt and send-state semantics. No migration or external side effect.
- A legacy unbundled continuation has no native policy principal pin. It retains its existing admitted semantics and must not be certified as equivalent to the modern reduced-budget bundle merely because this scope check exists.

## Codex assignment

Start from the exact merged source candidate. Run API-unit, API-scope and restricted PostgreSQL gates in dependency order: RUN-02, RUN-03, RUN-04, RUN-05, RUN-06. FND-02, RUN-01, TOOL-01 and CTX-01 are accepted. Keep full criteria and failure-case mappings for each card.

For this source change add focused positive and negative checks to the existing native continuation and capability fixtures:

1. Existing paused parent and staged queued child, relinked child before and after a send, historic parent context inspection, exact repeated resume intent and both supported grant/currency cases must remain valid.
2. Reject a child from another Turn or conversation, a changed request key, foreign owner or Agent, mismatched Project/executor binding, revoked membership, a second child or a replaced lineage. Verify no provider send, new reservation, copied output or extra receipt is produced after denial.
3. Reject a forged checkpoint digest, changed policy/price/capacity/context/skill pins, tampered parent call manifest and changed receipt bytes. Missing, unknown and mismatched provider effects stay non-resumable. Current-context inspection must return unavailable instead of presenting forged continuation metadata as current.
4. Preserve completed receipts, exact historical manifest hashes, one child, reduced tool and model allowance, both cost units, idempotency, and SQLite/PostgreSQL contention behavior. Include legacy no-tool and single-tool paths and explicitly record any remaining cumulative-budget gap.
5. Exercise RUN-02 approved finite quote, changed scope/cap, concurrent change, queued Project revocation; RUN-04 typed input/final output authenticity; RUN-05 stop/claim races, in-flight unknown, restart and late results; RUN-06 the full canonical negative matrix. Do not waive predecessor gates.

Record exact SHA, commands, actual counts, failures, environment and evidence in Git. Send any source defect back to the implementation owner. No production deployment or real provider spend. FND-05 remains an actual human review; no model approval substitutes for it. No tests, builds, validation or deployment executed by the source owner.

The final source follow-up separates staged admission from dispatch/inspection: `allow_pending_link` is enabled only in the transaction that creates the child. Require exactly one persisted child row and an actual linked Turn for all later uses. Codex must additionally exercise an orphan queued child, an admission rollback, a duplicated lineage and replay after successful relinking.
