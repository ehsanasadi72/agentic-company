---
name: agentic-ux-journey
description: Diagnose or redesign a user journey in Agentic Company when work is hard to start, follow, hand off, or review. Use for navigation, onboarding, interaction hierarchy, and UX audits of a specific flow.
---

# Plan an Agentic Company user journey

Read [DESIGN.md](../../../DESIGN.md) and open the relevant route in a Local or fixture-backed preview. Use the user's role and starting point. The [sample journeys](../../../docs/WORKSPACE.md) provide synthetic data for baseline work and review.

- Walk through the path from entry to an observable outcome. Note where the user has to guess the next action, loses the workspace or project context, or sees a state without enough information to act.
- Check the work semantics in [architecture](../../../docs/ARCHITECTURE.md) when a task, Agent Run, review, or external effect appears in the same flow. Identify which record establishes the state and what evidence the operator can open.
- Prefer one change that removes the most consequential friction on the path. List the affected screens, the available action for the relevant role, and what the user sees when the action is blocked or the result is uncertain.
- State acceptance as a visible behavior. For example, a returning reviewer can open the linked evidence, make the authorized decision, and return to the same filtered queue.

Keep observed behavior separate from proposed changes. Label any part that needs real user or provider acceptance.
