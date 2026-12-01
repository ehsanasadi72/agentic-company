# Agentic Company

**A self-hosted workspace for a company of human and AI specialists.**

Agentic Company brings people, AI specialists, projects and durable work into one workspace. Define an outcome, assign accountable owners, follow execution and review the evidence behind a result.

The platform keeps business work, model execution, authorization, cost, QA and external effects as distinct records. Models provide inference; the product owns agent identity, work state, permissions and review decisions.

## Project status

This branch is the published **0.3.0-alpha.1** line. It is an early self-hosted alpha, not a production-readiness claim.

- **Stable local path:** a single trusted operator can explore a keyless sample workspace, Projects, Tasks, ownership, prerequisites and versioned Knowledge.
- **Configured model path:** Assistant replies and agent consultations require an assigned model profile and its capacity, pricing and workspace budget configuration.
- **Experimental:** network/OIDC installation, workspace administration and approved MCP catalog discovery. Validate these paths against the documented limitations before using real team data.
- **Not included as a shipped promise:** general remote MCP tool invocation from an agent run, a complete autonomous company lifecycle, or production-grade multi-tenant operations.

For the active development candidate, see the [develop branch](https://github.com/ehsanasadi72/agentic-company/tree/develop). Its expanded architecture, capability inventory and 171-card M0-M9 program are development scope and must not be confused with this published alpha.

## Try it locally

The supported exploration path targets Linux x86-64 with Git, Docker Engine and Compose 2.24 or later, Python 3.12 or later, and Make.

```bash
make local-init
make local-doctor
make local-up
make local-smoke
python3 scripts/demo_workspace.py
```

Open the printed **Sample tasks** link. The fictional workshop includes an invitation draft in Knowledge, a review task assigned to you, and a follow-up that waits for the review. Stop the services with `make local-down`; database volumes are preserved.

For a software-oriented example:

```bash
python3 scripts/demo_workspace.py --scenario software
```

The preview-release project includes a release-notes task that waits for recorded API-health evidence. Both examples can share the same Local workspace.

- [Deployment and troubleshooting](docs/DEPLOYMENT.md)
- [First workspace walkthrough](docs/WORKSPACE.md)

## Product architecture

The current application uses a React/Vite workspace, a FastAPI service, PostgreSQL and explicit worker roles. Agents are business identities with separately configured models, Skills and tool grants. Project, task, mission, run and external-effect state retain their own authority and provenance.

The wider product direction is a native-first execution lifecycle: a scoped request becomes an approved plan, bounded native work produces an inspectable result, and a human reviews the exact evidence. Optional model providers and protocols do not replace the native work domain.

- [Architecture](docs/ARCHITECTURE.md)
- [Public readiness and limitations](docs/PUBLIC_READINESS.md)
- [Model connections](docs/MODEL_CONNECTIONS.md)
- [MCP catalog management](docs/MCP_CATALOG.md)
- [Operations](docs/OPERATIONS.md)

## Alpha roadmap

The published alpha focuses on four operator journeys:

1. Set up and explore a workspace without a model key.
2. Organize Projects, Goals, Tasks, owners and prerequisites.
3. Configure an Assistant and follow work through its actual recorded state.
4. Review the available result and prepare a reproducible installation/release.

The full product roadmap is maintained on the [develop branch](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/PROGRAM_ROADMAP.md). It is a target plan, not a list of capabilities shipped in this alpha.

## Contributing and security

- [Contributing guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Release and upgrade guide](docs/RELEASING.md)

Public repository-authored content is English. User-authored workspace content retains its own language. Examples use fictional data and reserved domains; never commit credentials, private workspace records or installation-specific secrets.

Licensed under [Apache-2.0](LICENSE).
