---
name: agentic-ui-review
description: Review Agentic Company UI implementations and redesigns for visual quality, understandable workflows, accessibility and regressions. Use to evaluate a complete journey, compare reference and implementation, or reproduce an observed interface defect.
---

# Review Agentic Company UI

Read the affected contract in [DESIGN.md](../../../DESIGN.md) and [REDESIGN.md](../../../docs/design/REDESIGN.md). Use the journey's original starting state, operator role and expected outcome. Use synthetic records for writes; distinguish the [design reference](../../../docs/design/prototype/index.html) from the running production app.

1. Follow the normal entry path through action, feedback, detail and return. Check whether the operator can locate the feature, identify the next step, understand the result and resume the previous context. Verify direct links and browser Back when the change affects navigation.
2. Compare the same content and viewport before and after. Inspect hierarchy, composition, typography, density, action emphasis and useful feature visibility. For a broad redesign, cover Home, Work and Mission with populated data; an attractive empty state or component sheet is insufficient evidence.
3. Check status meaning against the authoritative record. A saved request, model response, reported completion, advisory review, QA decision and external outcome must remain distinguishable. Inspect the exact target and revision of a decision and avoid stronger success claims than the evidence supports.
4. Exercise reachable exceptions such as missing setup, empty results, failed/stale reads, unknown outcomes and restricted roles. Check keyboard focus, dialog return, required-field feedback, responsive reading order and long mixed-direction user content as relevant. Inspect both themes for visual changes.
5. Reuse the relevant [accessibility](../../../scripts/smoke_ux1_accessibility_browser.py), [responsive](../../../scripts/smoke_ux1_responsive_data_browser.py) or [Assistant](../../../scripts/smoke_workspace_assistant_browser.py) smoke check after reading its fixture requirements. Add or adjust focused regression coverage when behavior changes. Stop once the concrete remaining risks and required gates are resolved.

Report findings by user impact with **route, role and viewport; expected and observed behavior; reproduction; evidence**. Separate static checks, browser observations, real-service checks and user research. State unverified cases explicitly; screenshots do not prove backend execution, and an unavailable browser is not a visual pass.
