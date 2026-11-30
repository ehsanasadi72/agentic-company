---
name: agentic-ux-journey
description: Diagnose or redesign an Agentic Company user journey when work is hard to start, follow, hand off or review. Use for navigation, onboarding, information hierarchy, feature discovery and substantial multi-screen UX changes.
---

# Plan an Agentic Company user journey

Read [DESIGN.md](../../../DESIGN.md) and the relevant journey and screen contract in [REDESIGN.md](../../../docs/design/REDESIGN.md). Use [the sample workspace](../../../docs/WORKSPACE.md) for synthetic work and review. Read [architecture](../../../docs/ARCHITECTURE.md) when a proposal, Agent Run, decision or external effect appears in the flow.

1. Establish the operator's job, role, starting route, available records and action-specific readiness. Separate a first visit from returning to existing work. Keep manual work usable when model setup is irrelevant.
2. Follow the current path to an observable outcome in a Local or fixture-backed preview when available. Record what is observed, inferred from code or screenshots, and still unverified. Identify unclear choices, lost context, missing feedback and difficult return paths.
3. Define the proposed path, screen priorities and next action. Keep the work object, expected result and relevant context discoverable. Reuse presentation only when it supports the job; redesign navigation and composition when they cause the friction.
4. Identify each authoritative record and boundary: request saved, model invoked, result submitted, review recorded and external effect. Preserve role, revision, privacy and scope semantics; do not collapse these events into generic completion.
5. Hand off a bounded scenario to `agentic-ui-build`, with visible acceptance criteria and the relevant reference screens. Reuse that scenario with `agentic-ui-review` after implementation.

Produce a compact handoff containing: **job and starting state; current friction and evidence; proposed steps and affected screens; preserved contracts; observable acceptance**. Include missing or uncertain states only when the changed path can reach them.

Example acceptance: a reviewer opens the exact draft revision and its sources, understands the decision scope, records an authorized decision, and returns to the same filtered queue. A saved draft or a convincing screenshot alone does not establish this outcome.
