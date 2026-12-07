# Bounded interface review packet

Use this packet for one assigned screen/flow. Read [the program](../../../../docs/design/next/README.md) and its relevant contract. Keep a source review distinct from executed validation.

## 1. Identity and scope

- Review mode: source/design review or Codex-executed review.
- DSN card/gate and mapped canonical criteria, if explicitly assigned.
- Full source SHA and reference revision; build identity if executed.
- Screen/journey/Q IDs, route, user role, Workspace/Project scope and exact record revision.
- Fictional corpus/version, viewport, actual zoom, theme, density and environment.
- Observable user outcome and the complete entry/action/result/return path.
- Actual inspected artifacts: source, historical capture, new fixture capture, service result or user session. Missing artifacts are named.

## 2. Findings table

| ID | Severity | User impact | Expected contract | Observed fact / source inference | Reproduction or source path | Evidence | Owner |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Assigned finding ID | Critical / major / minor | Concrete consequence | Exact criterion and state | Label uncertainty explicitly | Minimal steps or code location | Exact file/hash/receipt | ChatGPT / Codex / owner |

Critical: authority/privacy breach, wrong-target decision, false verified success, duplicate paid/effectful action risk or inaccessible essential operation. Major: ordinary task cannot be completed reliably, recoverable work is lost, main content is displaced/clipped or comprehension fails. Minor: localized inconsistency that preserves task completion and meaning. Explain severity; do not label every visual preference critical.

Do not invent observed behavior from source. For example, a missing overflow rule is a source risk; a captured whole-page overflow at a named effective width is an observation. A previous screenshot can show a historical hierarchy concern, not the current build's condition.

## 3. Coverage and rubric

List the assigned positive scenario, recoverable failure, scope/staleness case, unknown-submit behavior, keyboard path and responsive/theme profiles. Use PASS/FAIL/PARTIAL/BLOCKED/SKIPPED/NOT_RUN only for their actual evidence meaning. Give a reason for each non-applicable dimension separately.

Score task clarity, hierarchy/density, typography/reading, consistency/brand, interaction continuity, responsive usefulness and trust/comprehension only when the relevant artifact can be assessed. Use 0–4 with a concrete reason. Source-only review leaves rendered quality and user-task timing unmeasured. Apply every critical veto before summarizing scores.

Record the owner decision as not requested, pending, accepted for exact scope, or changes requested. Absence of rejection is not approval. Routine source improvements within an assigned contract do not need a new owner approval step.

## 4. Correction and retest handoff

For each production defect, name the affected module/component, intended behavior, preserved domain invariant, smallest bounded fix and exact Codex reproduction. A correction that requires a new API/state/grant is a contract dependency, not permission for a styling task to invent backend authority.

For each reference mismatch, identify whether the implementation departed from the chosen contract or the contract itself needs an explicit revision. Preserve prior evidence when a direction changes. Update expected snapshots only after that change is recorded and the implementation is independently checked.

## 5. Close the report accurately

Summarize what can be concluded, what remains unverified, the highest-impact defect and next responsible owner. Attach the exact changed-scope evidence matrix. Keep test/build/browser/service/usability/owner results separate. Do not accept an unrelated card or issue from a favorable score, and do not claim final product-wide design acceptance from a component review.
