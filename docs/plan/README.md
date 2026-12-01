# Native platform implementation plan

## Unified delivery program

Start with the [M0-M9 unified roadmap](PROGRAM_ROADMAP.md). The program preserves the original 100 core cards, includes the 54 ecosystem extension cards and adds 17 [execution assurance](EXECUTION_ASSURANCE.md) cards. The core ledger and generated task views retain their original semantics. Run `python3 scripts/program_plan.py status` for the combined count-based report.

## Product outcome

Build Agentic Company into a complete, self-hosted workspace where an owner describes an outcome, the platform’s own agents plan and perform bounded work, the result remains inspectable, and a human can make the right decision on the exact evidence. The product owns agent identity, lifecycle, execution policy, memory, tools, collaboration, delivery and operations.

**Accepted direction: native agents are the core.** Hermes, OpenClaw, Agent Zero, Captain, Buzz, Hatchet and the other researched products inform individual patterns. Their agent runtimes are not prerequisites or a mandatory execution layer. Existing libraries, model-provider APIs, optional local inference, databases and container engines remain legitimate dependencies. Owning the platform does not require training a foundation model or rebuilding commodity infrastructure.

**Current design authority:** implement the supplied workspace-experience-v2 target and [recovery contract](../design/RECOVERY.md). The latest user direction supersedes earlier open-ended redesign exploration. Use actual production records; a prototype’s fake deliverables and live activity do not become supported capabilities.

## Read and execute

| Document | Purpose |
| --- | --- |
| [Baseline](BASELINE.md) | What exists, what is bounded, what remains missing, and the exact inspected revisions |
| [Decisions](DECISIONS.md) | Native-first ownership, target fidelity, supported audience and deliberate deferrals |
| [Architecture](ARCHITECTURE.md) | Extend existing services, durable workers and authorization rather than replacing the stack |
| [Contracts](CONTRACTS.md) | C1–C9 invariants that implementation cards preserve |
| [UX specification](UX_SPEC.md) | Complete user journeys and screen/state acceptance |
| [Roadmap](ROADMAP.md) | Seven dependency-driven waves and milestone exit conditions |
| [Task index](TASKS.md) | 100 bounded implementation and gate cards, generated from the canonical catalog |
| [Execution guide](HANDOFF.md) | Assign one card, reserve paths, review the patch and record actual evidence |
| [Validation](VALIDATION.md) | Unit, DB-role, browser, provider, isolation and operational checks, with honest skips |
| [Release](RELEASE.md) | Integration, migration, recovery, candidate evidence and acceptance boundaries |

`backlog.json` is the canonical task specification. `progress.json` is the execution ledger. Generated task pages are reading views: edit the JSON and run `render`, rather than editing generated cards. The recovery UI changes have their own implementation record; none silently marks a broader platform card complete. The current progress ledger is authoritative for the original 100 cards.

```bash
python3 scripts/implementation_plan.py validate
python3 scripts/implementation_plan.py next --limit 3
python3 scripts/implementation_plan.py show FND-01 --format prompt
python3 scripts/implementation_plan.py status
```

The CLI validates structure, dependencies, paths, conflicting ownership and supplied evidence metadata. It does not execute tasks, run agents, reserve ownership or verify the authenticity of external test reports. A coordinator still inspects the implemented commit and its evidence.

## Milestones

| Wave | User-visible result |
| --- | --- |
| P0 | A reconciled source baseline, fixed contracts and a faithful design target |
| P1 | A clearer workspace, useful onboarding and reliable validation foundations |
| P2 | Native research and writing produce a real versioned output with scoped review and recovery |
| P3 | Richer native tools, team collaboration, contexts and inspectable agent work |
| P4 | Bounded automation and tested capability improvement |
| P5 | A diagnosable, recoverable private installation with its supported model and identity matrix |
| P6 | A documented, tested release candidate with explicit limits and upgrade evidence |

The initial audience is an owner or small team directing research, writing, software and operational work in one installation. The first full native scenario is a synthetic preview-release brief: two pinned source revisions, a researcher, a writer, an exact deliverable revision and a human review. A second scenario exercises existing code execution and QA. A third turns a reviewed process into a bounded recurring routine. These are acceptance scenarios, not a software-only restriction on the product.

## Execution boundary

Audit evidence originally used design commit `a91815fffd0259341eccabc9c007e3706dfc2cb8`; current recovery implementation starts from Codex feature commit `55fdb1c4629b6f0fc5b1eb37fd926e4d67e6d10e`. FND-01 reconciles any subsequent integration drift before assignments. The recovery branch is `feat/workspace-design-recovery`, targeting `feat/workspace-first-work` for a focused review. No merge or production deployment is implied.

Repository `AGENTS.md`, security guidance, data preservation and current endpoint authority continue to apply. The plan is an additive target and ordered implementation contract, not a permission expansion. Public repository text remains English; user-authored content retains its language.

## Proposed next-scope extension

The owner has requested a Git/GitLab-like workspace repository, versioned registries, native protocol gateways and Keycloak integration. See [extension roadmap and implementation cards](ECOSYSTEM_EXTENSION.md), [Workspace Version Control](WORKSPACE_VERSION_CONTROL.md), [registries and interoperability](INTEROPERABILITY.md), and [Keycloak identity](KEYCLOAK_IDENTITY.md). These are proposed additional requirements, not completed tasks or changes to the current 100-card progress denominator. Keep native delivery and current design authority intact.
