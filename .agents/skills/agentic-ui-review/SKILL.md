---
name: agentic-ui-review
description: Review Agentic Company interface changes for clear user journeys, coherent visual quality, accessibility, truthful agent states and regressions. Use for a screen or flow review, reference comparison, responsive defect, or redesign gate; distinguish source inspection from Codex-executed acceptance.
---

# Review Agentic Company UI

Read [DESIGN.md](../../../DESIGN.md), the current [design program](../../../docs/design/next/README.md), the assigned screen/journey contract and [acceptance rules](../../../docs/design/next/ACCESSIBILITY_AND_VALIDATION.md). Use [the review packet](references/review-report.md) for the output. Consult [official references](../../../docs/design/next/REFERENCE_RESEARCH.md) only for the affected behavior.

## Select the review mode

- **Source/design review — ChatGPT:** inspect actual source, design contracts and existing labeled screenshots. Record intended behavior, observed artifact facts and unresolved inferences separately. Do not run tests, builds, validators, browser sessions, deployments or providers under the current ownership split. Hand execution cases to Codex.
- **Executed review — Codex assignment:** use the exact source, fictional records and declared environment. Execute the assigned applicable checks and record real evidence. Follow the [Codex handoff](../../../docs/design/next/CODEX_HANDOFF.md); coordinate production defects with ChatGPT.

The owner's December 7 redesign request authorizes this program's revised presentation. Older recovery-only composition rules describe a historical target. Preserve their evidence and backend invariants; do not reinterpret provisional FND-05 approval as final product-wide visual acceptance.

## Review one bounded journey

1. Identify card, route, actor, current target/revision, fixture, reference revision, viewport/theme and expected outcome. Read only the relevant contracts and directly affected source. Never expand a card into a whole-product restyle.
2. Trace entry, choice, action, pending state, result/detail and return. Check draft continuity, current scope, direct links, Back, loaded queue depth and focus return. In source mode, label these as intended/unverified until execution evidence exists.
3. Compare populated content at the same state and viewport. Inspect reading priority, one clear action for the current decision, legible typography, useful density, spacing and consistent component roles. A token match or attractive empty state is insufficient.
4. Check meaning against authority: saved request, quoted cost, running model, reported completion, exact document review, QA and external effect remain distinct. Reject fake progress and success. Unsupported future capabilities stay unavailable.
5. Cover the reachable failure and scope cases. Prioritize late responses after identity/Workspace change, stale review/quote, unknown submit, discarded drafts and denied metadata. Use the Q cases and applicable matrix rather than vague instructions to check everything.
6. Inspect keyboard/focus, dialog and picker behavior, narrow/reflow layout, mixed-direction user content, both themes and required zoom. Do not equate device scale factor with browser zoom, a headless check with screen-reader use, or a historical capture with current rendering.
7. Report each finding with severity, precise expected/observed distinction and the smallest actionable correction. Link evidence and the responsible owner. Keep visual judgment, usability observations, accessibility results and owner brand decision separately recorded.

## Apply the decision rule

Block the affected gate for private-data leakage, wrong-revision action, misleading success, duplicate-effect risk, lost drafts, inaccessible critical controls or unreachable primary content. Do not average those away with favorable visual scores. For other issues, use the defined rubric and record concrete departures.

Return **scope and exact candidate; evidence class; findings ordered by user impact; remaining NOT_RUN/BLOCKED checks; Codex assignment; owner visual decision status**. Say source-reviewed when only source was inspected. Do not mark accepted from this skill alone, close #114 from one screenshot, or make unrelated canonical-card completion claims.

