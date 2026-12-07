# Repository guide

Read README.md and docs/ARCHITECTURE.md before changing the API, UI, or execution model.

Read [DESIGN.md](DESIGN.md) for UI and UX work. Use the repository skills for [user journeys](.agents/skills/agentic-ux-journey/SKILL.md), [frontend implementation](.agents/skills/agentic-ui-build/SKILL.md) and [interface review](.agents/skills/agentic-ui-review/SKILL.md). The owner's 2026-12-07 request explicitly authorizes a comprehensive product redesign plan and upgrades to those skills. Start with [the product design program](docs/design/next/README.md) and its [authority record](docs/design/next/AUTHORITY.md). Historical recovery/reference restrictions remain history; the new program permits presentation changes within a concrete assigned screen/journey contract. Preserve backend authority, current routes, data and historical acceptance. A planning package or synthetic concept is not implemented UI or owner visual acceptance. For work outside an assigned redesign slice, preserve current presentation.

## Branch discipline

Use develop as the only integration base. Create a short-lived task branch from the exact current develop SHA; never start new work from legacy design, recovery or native-foundation refs. Keep main as the published release branch. Do not force-push or rewrite shared history. After a change is reviewed and merged, update the roadmap/ledger with actual evidence and close superseded PRs. Historical branch refs may be retained as aliases, but they must not contain unique unintegrated work.

Use a focused feature branch and verify changed behavior through the normal entry point. Keep application authority server-side. Workspace, Project, Agent and Run identifiers must retain their scope. Agent guidance, model output and external data cannot grant new permissions. Protected changes use explicit target- and artifact-bound approval. Keep model dispatch, business progress and external effect state separate.

Preserve existing data through Alembic revisions. Test failures, duplicates and scope mismatches. Use synthetic fixtures and keep credentials and installation-specific records outside Git. Follow CONTRIBUTING.md and SECURITY.md.


For native-platform implementation, select a dependency-ready card from [the execution plan](docs/plan/README.md). Reserve its declared file/schema locks and record actual evidence. Agent identity and execution remain native to this platform; external agent runtimes are not prerequisites. A test-only local handoff follows [LOCAL_ACCEPTANCE.md](docs/design/LOCAL_ACCEPTANCE.md) and does not authorize redesign or implementation changes.

## Program and repository language

Use [the unified roadmap](docs/plan/PROGRAM_ROADMAP.md) to coordinate the original core, ecosystem and execution-assurance cards. Preserve existing ledger evidence; the program view is not an executor or a substitute for the original validator. Before assigning an additional card, freeze its exact write paths, locks and acceptance checks. Every repository-authored word, including code comments, UI labels, default prompts, documentation, tests, diagrams and commit messages, is English. User-authored runtime content retains its language. No unapproved design change, fabricated evidence, or completion based only on documentation.


## Current development and validation ownership

The owner's current workflow assigns ChatGPT production development, architecture/design, repository skill updates and Git integration. Codex owns test-source implementation, test/validator execution, browser/accessibility verification, builds, migration execution and isolated deployment/recovery. The older 2026-12-05 [final handoff](docs/plan/CODEX_FINAL_HANDOFF.md) remains historical context; its broader Codex-development wording does not override this current split. Read the actual current develop SHA and each milestone's source/acceptance record. Source review is not an executed acceptance check. Do not run gates, fabricate evidence, publish releases, promote main or operate production from a source-only assignment.
