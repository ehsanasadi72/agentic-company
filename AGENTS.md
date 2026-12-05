# Repository guide

Read README.md and docs/ARCHITECTURE.md before changing the API, UI, or execution model.

Read [DESIGN.md](DESIGN.md) for UI and UX work. Use the relevant repository skill for [user journeys](.agents/skills/agentic-ux-journey/SKILL.md), [frontend implementation](.agents/skills/agentic-ui-build/SKILL.md), or [interface review](.agents/skills/agentic-ui-review/SKILL.md). For a substantial flow or multi-screen redesign, carry one scenario through journey planning, implementation and review. Use [the redesign specification](docs/design/REDESIGN.md) for the proposed target and [the implementation record](docs/design/IMPLEMENTATION.md) to distinguish reference work from migrated production behavior. For the current workspace recovery, follow [the accepted reference contract](docs/design/RECOVERY.md): preserve the supplied composition and hierarchy, and record necessary production-data substitutions. The earlier general redesign permission does not authorize alternate visual directions during implementation. Preserve the contracts below.

## Branch discipline

Use develop as the only integration base. Create a short-lived task branch from the exact current develop SHA; never start new work from legacy design, recovery or native-foundation refs. Keep main as the published release branch. Do not force-push or rewrite shared history. After a change is reviewed and merged, update the roadmap/ledger with actual evidence and close superseded PRs. Historical branch refs may be retained as aliases, but they must not contain unique unintegrated work.

Use a focused feature branch and verify changed behavior through the normal entry point. Keep application authority server-side. Workspace, Project, Agent and Run identifiers must retain their scope. Agent guidance, model output and external data cannot grant new permissions. Protected changes use explicit target- and artifact-bound approval. Keep model dispatch, business progress and external effect state separate.

Preserve existing data through Alembic revisions. Test failures, duplicates and scope mismatches. Use synthetic fixtures and keep credentials and installation-specific records outside Git. Follow CONTRIBUTING.md and SECURITY.md.


For native-platform implementation, select a dependency-ready card from [the execution plan](docs/plan/README.md). Reserve its declared file/schema locks and record actual evidence. Agent identity and execution remain native to this platform; external agent runtimes are not prerequisites. A test-only local handoff follows [LOCAL_ACCEPTANCE.md](docs/design/LOCAL_ACCEPTANCE.md) and does not authorize redesign or implementation changes.

## Program and repository language

Use [the unified roadmap](docs/plan/PROGRAM_ROADMAP.md) to coordinate the original core, ecosystem and execution-assurance cards. Preserve existing ledger evidence; the program view is not an executor or a substitute for the original validator. Before assigning an additional card, freeze its exact write paths, locks and acceptance checks. Every repository-authored word, including code comments, UI labels, default prompts, documentation, tests, diagrams and commit messages, is English. User-authored runtime content retains its language. No unapproved design change, fabricated evidence, or completion based only on documentation.


## Final Codex development and acceptance handoff

The owner directed the next implementation and validation pass to Codex on 2026-12-05. Start with [the final handoff](docs/plan/CODEX_FINAL_HANDOFF.md), the actual current develop SHA and each milestone's current implementation status. Codex may implement remaining declared source gaps, resolve integration defects, write tests and run isolated builds/acceptance rehearsals. Earlier phase-specific handoffs describe historical test-only ownership; the final handoff extends it to remaining scoped development. This does not authorize an arbitrary redesign, new roadmap milestone, production deployment, paid external effect, main promotion, or release publication. Keep the existing scope, security contracts, typed evidence and branch discipline.
