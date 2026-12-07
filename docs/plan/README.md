# Native platform implementation plan

## Unified delivery program

Start with the [M0-M9 unified roadmap](PROGRAM_ROADMAP.md). The program preserves the original 100 core cards, includes the 54 ecosystem extension cards and adds 17 [execution assurance](EXECUTION_ASSURANCE.md) cards. The core ledger and generated task views retain their original semantics. Run `python3 scripts/program_plan.py status` for the combined count-based report.

M8 development checkpoint: [implementation status](M8_IMPLEMENTATION_STATUS.md) and [Codex handoff](CODEX_M8_HANDOFF.md). Source coverage and accepted completion remain separate.

M9 release preparation: [implementation status](M9_IMPLEMENTATION_STATUS.md), [candidate record](../acceptance/release-candidate.md) and [final Codex development and validation handoff](CODEX_FINAL_HANDOFF.md). The program contains ten milestones, M0 through M9; no M10 card is defined.

## Product design expansion — high owner priority

The [2026-12-07 product design program](../design/next/README.md) turns the owner's request for a simple, attractive and professional whole-product interface into 12 phases, 64 source-development cards, 12 Codex gates, 32 screen contracts and 16 complete journeys. It upgrades the three repository design skills and supplies exact component/state contracts and proposed visual references for bounded agents. This is future planning, not current UI completion or a new M10 milestone. Preserve existing source work, canonical acceptance and the paused Memory program. See [the roadmap](../design/next/ROADMAP.md) and [authority](../design/next/AUTHORITY.md).

## Product outcome

### Native Memory supplemental program

The owner requested a complete memory capability plan for later implementation. [Native Memory](memory/README.md) records 14 phases, 80 development cards and 14 Codex gates, plus current-source mapping, six-tool references, architecture, common implementation contracts, dependency/progress JSON and an agent execution guide. Every new card is planned / NOT_RUN. The original 171-card catalog and acceptance remain unchanged; this is a supplemental work breakdown, not M10 or a claim that memory implementation is complete. Read [the phase roadmap](memory/ROADMAP.md) and [single-card execution guide](memory/AGENT_EXECUTION_GUIDE.md) before future assignments.

Build Agentic Company into a complete, self-hosted workspace where an owner describes an outcome, the platform’s own agents plan and perform bounded work, the result remains inspectable, and a human can make the right decision on the exact evidence. The product owns agent identity, lifecycle, execution policy, memory, tools, collaboration, delivery and operations.

**Accepted direction: native agents are the core.** Hermes, OpenClaw, Agent Zero, Captain, Buzz, Hatchet and the other researched products inform individual patterns. Their agent runtimes are not prerequisites or a mandatory execution layer. Existing libraries, model-provider APIs, optional local inference, databases and container engines remain legitimate dependencies. Owning the platform does not require training a foundation model or rebuilding commodity infrastructure.

**Current design authority:** the owner-authorized [product design program](../design/next/README.md) governs future assigned redesign slices. The workspace-experience-v2 [recovery record](../design/RECOVERY.md) remains historical evidence. Use actual production records and the chosen concrete shared reference; a prototype’s synthetic deliverables and activity do not become supported capabilities.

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
| [Implementation status](IMPLEMENTATION_STATUS.md) | Separate M0/M1 code completion from Codex-owned acceptance evidence |
| [M4 implementation status](M4_IMPLEMENTATION_STATUS.md) | Routine template development and execution blockers |
| [M4 Codex handoff](CODEX_M4_HANDOFF.md) | Routine lifecycle, scope, model/budget, scheduling preview and browser checks |
| [M5 implementation status](M5_IMPLEMENTATION_STATUS.md) | Initial immutable Agent/Skill history and remaining Workspace GitOps development |
| [M5 Codex handoff](CODEX_M5_HANDOFF.md) | Migration, integrity, authorization and browser checks for the exact merged candidate |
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

## M0 foundation briefs

- [Authoritative resource and revision inventory](extension-briefs/E-FND-01.md)
- [Typed resource/revision/commit contract](extension-briefs/E-FND-02.md)
- [Identity and protocol security contract](extension-briefs/E-FND-03.md)
- [Version-control design journeys](extension-briefs/E-FND-04.md)
- [Extension freeze gate](extension-briefs/E-GATE-00.md)
- [Mission contract and evidence semantics](assurance/A-01.md)
- [Company constitution](assurance/A-02.md)

## Execution boundary

The canonical integration branch is develop. Start every new implementation task from the exact current develop head and create a short-lived task branch with explicit file/schema ownership. The historical design source was a91815fffd0259341eccabc9c007e3706dfc2cb8; the first-work, recovery and native implementation inputs were 55fdb1c4629b6f0fc5b1eb37fd926e4d67e6d10e, 0979e820eb7c64723a76a2dd3a3608054b3e7c1b and f78b14638467a62e90e4704050fd52095a8bbaba. All are integrated into develop. The published main history is also preserved in develop ancestry; main remains the release branch.

The old feature/design branch names are historical aliases, not current assignment bases. Their useful commits remain in Git history, and the refs are fast-forwarded to the consolidated develop commit so no unique work remains stranded. PRs #24 and #28 were merged; stacked PRs #25-#27 were closed after their commits were retained in develop. See [the integration checkpoint](INTEGRATION.md) for exact branch and workflow provenance.

Repository AGENTS.md, security guidance, data preservation and current endpoint authority continue to apply. The plan is an additive target and ordered implementation contract, not a permission expansion. Public repository text remains English; user-authored content retains its language.

## Proposed next-scope extension

The owner has requested a Git/GitLab-like workspace repository, versioned registries, native protocol gateways and Keycloak integration. See [extension roadmap and implementation cards](ECOSYSTEM_EXTENSION.md), [Workspace Version Control](WORKSPACE_VERSION_CONTROL.md), [registries and interoperability](INTEROPERABILITY.md), and [Keycloak identity](KEYCLOAK_IDENTITY.md). These are proposed additional requirements, not completed tasks or changes to the current 100-card progress denominator. Keep native delivery and current design authority intact.


