---
name: agentic-ui-build
description: Implement or substantially redesign Agentic Company frontend screens and complete user flows. Use for visual hierarchy, navigation, forms, responsive layouts, work and artifact surfaces, and shared React components while preserving application contracts.
---

# Build Agentic Company UI

Read [DESIGN.md](../../../DESIGN.md), the affected screen and journey in [REDESIGN.md](../../../docs/design/REDESIGN.md), and the current implementation. Use the `agentic-ux-journey` handoff for a substantial flow; for a small fix, state its entry point and expected result directly. Inspect the [interactive reference](../../../docs/design/prototype/index.html) as a design proposal with synthetic data, not a source of backend capabilities.

1. Separate stable contracts from replaceable presentation. Preserve server authorization, workspace/project scoping, direct URLs, artifact revisions and execution boundaries. Recompose the shell or page when that improves the requested journey; the nearest existing layout is not an automatic design requirement.
2. Use [tokens.css](../../../apps/web/src/ui/tokens.css) and [Primitives.tsx](../../../apps/web/src/ui/Primitives.tsx) for production visual roles and shared controls. Evolve these together rather than adding a parallel theme or broad selectors that make every button primary. Keep documented current tokens distinct from proposed reference styling.
3. Build the entire affected path with real content: entry, action, feedback, detail and return. Preserve drafts, attachments, selected context and queue state as relevant. Keep one prominent action per current decision; place cancel and alternatives beside their context.
4. Use [routes.ts](../../../apps/web/src/routes.ts), navigation helpers and [Access.tsx](../../../apps/web/src/Access.tsx). Derive labels, counts and available actions from their authoritative records. Preserve status precedence and show QA separately from task and model state.
5. Give required, unavailable, loading, failed and uncertain states specific feedback. Do not fabricate live activity, progress, search coverage, successful execution or tool capabilities. Keep a prototype's local simulated actions visibly separate from production operations.
6. Inspect the affected screens at realistic desktop and narrow widths, in both themes when styling changes. Compare composition, reading order, text size and meaningful interaction with the reference; do not accept a code-only match as visual verification. Run the relevant existing checks for changed behavior, then hand the same scenario to `agentic-ui-review`.

Report **what changed and why; what is backed by production contracts; what was verified; remaining limits**. Record preview or browser unavailability accurately and continue checks that are possible. Do not claim user acceptance from internal review or a static concept.
