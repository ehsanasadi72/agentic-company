# Agentic Company

**Build a company staffed by AI agents.**

Agentic Company is a self-hosted workspace for organizing agents into company roles, assigning work toward shared goals, and reviewing what gets delivered.

A company owner sets goals and defines how work gets approved. Agents can be configured for roles such as planning, research, implementation, and review. Work stays connected to its owner, current status, and evidence.

## Project status

This branch contains the first self-hosted alpha candidate. Its source is staged for review and clean-install verification.

## Try the candidate locally

Requirements are Git, Docker Engine with Compose 2.24 or later, Python 3.12 or later, and Make.

```bash
make local-init
make local-up
make local-smoke
python3 scripts/demo_workspace.py
```

The sample command creates two synthetic business tasks without sending traffic to a model. See [deployment](docs/DEPLOYMENT.md) for the Local profile and [public readiness](docs/PUBLIC_READINESS.md) for scope and remaining work.

- [Alpha roadmap](docs/ROADMAP.md)
