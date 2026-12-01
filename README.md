# Agentic Company

**Build, run, govern and evolve an agentic organization.**

Agentic Company is a self-hosted, native-first operating system for AI-assisted organizations. Describe an outcome, approve a scoped plan, delegate bounded work, inspect actual evidence and review the exact result. The goal is reliable execution of the requested work, not an agent's unsupported claim of completion.

![Agentic Company target architecture](docs/assets/program-architecture.svg)

The platform owns its Agent identities, lifecycle, execution harness, collaboration, tools, context, memory, deliverables and approval decisions. The following architecture and roadmap describe the target; see Alpha scope below for current behavior.

## Project status

This branch contains the first self-hosted alpha candidate. Its source is staged for review and clean-install verification.

## Try the candidate locally

Start on Linux x86-64 with Git, Docker Engine with Compose 2.24 or later, Python 3.12 or later, and Make.

```bash
make local-init
make local-doctor
make local-up
make local-smoke
python3 scripts/demo_workspace.py
```

Open the printed **Sample tasks** link. The fictional workshop project includes an invitation draft in Knowledge, a review task assigned to you, and a follow-up that waits for your review. Run `make local-down` to stop the services and keep the data. [Deployment and troubleshooting](docs/DEPLOYMENT.md)

For a software example, seed a preview release project with `python3 scripts/demo_workspace.py --scenario software`. Its release notes task waits for recorded API health evidence. Both examples can share the same Local workspace. [Walk through the examples](docs/WORKSPACE.md)

## Alpha scope

- **Available in Local.** Workspaces, Projects, tasks with owners and prerequisites, and versioned Knowledge. The sample runs without a model key.
- **Requires configuration.** Assistant replies and agent consultations use an assigned model profile with capacity, pricing, and workspace budget.
- **Experimental.** Network installations with OIDC and workspace administration, and discovery of approved MCP servers.
- **Planned.** Invoking remote MCP tools from an agent run and installing third-party plugins. [Public readiness](docs/PUBLIC_READINESS.md)

- [Alpha roadmap](docs/ROADMAP.md)


## Development roadmap

![Agentic Company product roadmap](docs/assets/program-roadmap.svg)

| Milestone | Product area |
| --- | --- |
| M0 | Foundation |
| M1 | Workspace UX |
| M2 | Verified Execution |
| M3 | Team & Identity |
| M4 | Automation |
| M5 | Workspace GitOps |
| M6 | Protocols & Ecosystem |
| M7 | Evaluation & Memory |
| M8 | Production Readiness |
| M9 | Release & Adoption |

The [unified program roadmap](docs/plan/PROGRAM_ROADMAP.md) covers 171 planned and existing implementation/acceptance cards. It preserves the [100-card core ledger](docs/plan/TASKS.md), [ecosystem extension](docs/plan/ECOSYSTEM_EXTENSION.md) and [execution-assurance requirements](docs/plan/EXECUTION_ASSURANCE.md). Run `python3 scripts/program_plan.py status` for current accepted-card counts. Counts are not production readiness or estimated delivery time.

Target capability areas: mission contracts and evidence-bound delivery, native Agent Harness and durable recovery, versioned registries, Workspace GitOps, private MCP gateway/server, A2A and ACP adapters, Keycloak identity, bounded automation, AgentOps, evaluation and memory. Optional adapters do not replace the native runtime. See the [implementation plan](docs/plan/README.md), [architecture](docs/plan/ARCHITECTURE.md), [Workspace GitOps](docs/plan/WORKSPACE_VERSION_CONTROL.md), [interoperability](docs/plan/INTEROPERABILITY.md), [identity](docs/plan/KEYCLOAK_IDENTITY.md), [validation](docs/plan/VALIDATION.md) and [design recovery](docs/design/RECOVERY.md).

Repository-authored content is English. User-authored content within the application retains its language.
