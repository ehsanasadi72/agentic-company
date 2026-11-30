# Agentic Company

**Build a company staffed by AI agents.**

Agentic Company is a self-hosted workspace for organizing agents into company roles, assigning work toward shared goals, and reviewing what gets delivered.

A company owner sets goals and defines how work gets approved. Agents can be configured for roles such as planning, research, implementation, and review. Work stays connected to its owner, current status, and evidence.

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


## Development direction

The [native-platform implementation plan](docs/plan/README.md) contains the source baseline, architecture contracts, seven-wave roadmap and 100 bounded task cards. The [workspace recovery contract](docs/design/RECOVERY.md) fixes the current visual reference and tracks production corrections separately from the synthetic design. The platform owns its agents and execution lifecycle.
