# Deploy Agentic Company

## Explore locally

Use Linux x86-64, Docker Engine with Compose 2.24 or later, Python 3.12 or later, Git, Make, and at least 4 GiB of free workspace disk. The Local profile builds images from source and binds Web and API to `127.0.0.1`. The first build fetches base images from the public ECR mirror of Docker Official Images and dependencies from the Python and npm registries.

```bash
make local-init
make local-config
make local-doctor
make local-up
make local-smoke
python3 scripts/demo_workspace.py
```

Open the printed **Sample tasks** link. Read the fictional invitation in Knowledge, start the review task and report its outcome. The follow-up becomes available when the review is reported done. The demo also prints links to the Project and invitation. Local mode is for a single trusted operator. For access over a network, use the OIDC server profile.

You can also run these commands from an extracted review source archive after verifying its SHA-256 checksum. Record its revision from the bundle's `release.json`. Local images built from extracted source carry the `unreleased` revision label because the folder has no Git checkout to verify. [Review bundles](RELEASING.md#review-a-source-bundle)

Local configuration is kept in `.local/local.env`. If the default ports are in use, set `AGENTIC_COMPANY_WEB_PORT` and `AGENTIC_COMPANY_API_PORT` there and pass the matching ports to the demo script. Start the first installation with a new Compose project and empty database and workspace volumes. `make local-down` keeps database volumes.

### Troubleshoot the first start

- If Make selects an older Python, pass `PYTHON=python3.12` to the Make commands or select a Python 3.12+ interpreter on your shell path.
- If a registry pull fails, read the registry and image named in the build output. Verify that the Docker daemon can reach the public ECR registry. Package installation also needs access to the Python and npm registries.
- If Web or API fails to start, run `make local-status` and `docker compose --env-file .local/local.env logs --tail=60 api web`. Use `make local-smoke` to check the API, Web page and Web-to-API path after correcting the error.
- If a worker stops, find its service name in `make local-status` and inspect its logs with the same Compose command. The sample tasks use manual progress. A model-backed reply also needs a configured provider, Agent binding and workspace budget.

## Connect a model

The [model connection guide](MODEL_CONNECTIONS.md) covers private credential storage, model limits and rates, Workspace budget, Agent assignment, and the first confirmed reply.

## OIDC server profile

Start with `make server-init` on the destination host. Complete `.local/server.env` using `examples/server.env.example` as a field reference. Set the full reviewed source revision as `AGENTIC_COMPANY_RELEASE`. Configure an HTTPS browser origin and a distinct OIDC client with the `/api/auth/callback` redirect URI. Set `AGENTIC_COMPANY_OIDC_ADMIN_SUBJECTS` to the operator's stable `sub` claim according to the example. Write the client secret to its managed private file through the server secret command. Keep `.local/` outside the exported checkout and protect its permissions.

Run `make server-doctor`, followed by `make server-install` on the target. It builds the tagged API and Web images, provisions database roles as configured, migrates the schema, starts the stack, and checks its endpoints. The server Web port binds to loopback so it can sit behind a trusted HTTPS proxy. The repository's `deploy/nginx/tls-site.conf.example` file shows the origin and API forwarding configuration.

After sign-in, open **Settings → Access, audit and operations**. Grant workspace roles by OIDC subject. Test sign-in, sign-out, and revocation with a separate account before bringing in private data. The seeded Local demo uses ordinary Tasks and requires no OIDC or model calls.

## Discover MCP tools

Set `AGENTIC_COMPANY_APPROVED_MCP_URLS` in the instance environment to a JSON array of exact HTTPS endpoint URLs. The Docker profile passes it to the API. Use **Settings → MCP servers** to register an approved endpoint, explicitly discover its tool list, inspect the schema and hash, or disable it. This alpha supports stateless JSON discovery for MCP 2025-11-25. Endpoint credentials, server-sent events, and model tool invocation are tracked in [public readiness](PUBLIC_READINESS.md).

## Data and upgrades

Use `make server-report` for the exact deployed source revision, image identity, and schema. Before upgrades, make a protected backup with `make server-backup` and validate a restoration to a separate empty installation. See `make help` for `server-validate-backup`, `server-restore`, and `server-upgrade` and for the required confirmation flags. Backup media carries workspace data and must receive the same access controls as the live installation. Private keys and credentials have their own recovery procedure.

[Operations and recovery](OPERATIONS.md)

## Production readiness source checkpoint

Before running a candidate with M8 changes, read the [operations contracts](OPERATIONS.md) and [M8 Codex handoff](plan/CODEX_M8_HANDOFF.md). Readiness includes explicit critical PostgreSQL scope constraints. Additive migration 0137 preserves signature provenance. All upgrade, restore, role, identity and live-provider evidence remains required; no acceptance is inferred from source integration.

## Candidate operator handoff

Follow the [candidate user journeys](USER_JOURNEYS.md) and [upgrade and recovery packet](UPGRADE_RELEASE_PACKET.md) for the next isolated validation pass. No production readiness claim is implied by the merged source.

The [local capacity observations](acceptance/CAPACITY.md) record the tested load, hardware and measured recovery times. Supported-host capacity remains an open gate.
