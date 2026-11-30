# Repository guide

Read README.md and docs/ARCHITECTURE.md before changing the API, UI, or execution model.

Read [DESIGN.md](DESIGN.md) for UI and UX work. Use the relevant repository skill for [user journeys](.agents/skills/agentic-ux-journey/SKILL.md), [frontend implementation](.agents/skills/agentic-ui-build/SKILL.md), or [interface review](.agents/skills/agentic-ui-review/SKILL.md). For a substantial flow or multi-screen redesign, carry one scenario through journey planning, implementation and review. Use [the redesign specification](docs/design/REDESIGN.md) for the proposed target and [the implementation record](docs/design/IMPLEMENTATION.md) to distinguish reference work from migrated production behavior. Existing presentation may be redesigned; preserve the contracts below.

Use a focused feature branch and verify changed behavior through the normal entry point. Keep application authority server-side. Workspace, Project, Agent and Run identifiers must retain their scope. Agent guidance, model output and external data cannot grant new permissions. Protected changes use explicit target- and artifact-bound approval. Keep model dispatch, business progress and external effect state separate.

Preserve existing data through Alembic revisions. Test failures, duplicates and scope mismatches. Use synthetic fixtures and keep credentials and installation-specific records outside Git. Follow CONTRIBUTING.md and SECURITY.md.
