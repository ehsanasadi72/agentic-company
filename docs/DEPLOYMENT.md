# Deploy Agentic Company

## Explore locally

Use Docker Engine with Compose 2.24 or later, Python 3.12 or later, Git, and Make. The Local profile builds the images and binds the Web and API ports to `127.0.0.1`.

```bash
make local-init
make local-config
make local-doctor
make local-up
make local-smoke
python3 scripts/demo_workspace.py
```

Open `http://localhost:5173`. The demo creates a synthetic team and two ordinary work items. Local mode is for a single trusted operator. For access over a network, use the OIDC server profile.

Local configuration is kept in `.local/local.env`. If the default ports are in use, set `AGENTIC_COMPANY_WEB_PORT` and `AGENTIC_COMPANY_API_PORT` there and pass the matching ports to the demo script. Start the first installation with a new Compose project and empty database and workspace volumes. `make local-down` keeps database volumes.

## Connect a model

Open a workspace and visit **Settings → Model connections**. Create a supported connection (for example, an OpenAI-compatible HTTPS endpoint), register the model and its capacity and pricing, and bind the model in the agent's configuration. A user confirms the estimated maximum before requesting a paid response. The setup can be explored with no model configured.

Under **Edit model → Model compatibility**, a workspace admin can allow approved Assistant image inputs after validating support with a synthetic image on that connection. A separate optional field accepts the exact alternate model ID the provider reports in responses. By default image input is off and the response must identify the requested model. Image access still requires consent for the current attachment manifest. Reconfirming a changed connection resets both compatibility settings. Pending runs prepared with a previous profile version require a new request.

## OIDC server profile

Start with `make server-init` on the destination host. Complete `.local/server.env` using `examples/server.env.example` as a field reference. Set the full reviewed source revision as `AGENTIC_COMPANY_RELEASE`. Configure an HTTPS browser origin and a distinct OIDC client with the `/api/auth/callback` redirect URI. Set `AGENTIC_COMPANY_OIDC_ADMIN_SUBJECTS` to the operator's stable `sub` claim according to the example. Write the client secret to its managed private file through the server secret command. Keep `.local/` outside the exported checkout and protect its permissions.

Run `make server-doctor`, followed by `make server-install` on the target. It builds the tagged API and Web images, provisions database roles as configured, migrates the schema, starts the stack, and checks its endpoints. The server Web port binds to loopback so it can sit behind a trusted HTTPS proxy. The [Nginx template](../deploy/nginx/tls-site.conf.example) shows the origin and API forwarding configuration.

After sign-in, open **Settings → Access, audit and operations**. Grant workspace roles by OIDC subject. Test sign-in, sign-out, and revocation with a separate account before bringing in private data. The seeded Local demo uses ordinary Tasks and requires no OIDC or model calls.

## Discover MCP tools

Set `AGENTIC_COMPANY_APPROVED_MCP_URLS` in the instance environment to a JSON array of exact HTTPS endpoint URLs. The Docker profile passes it to the API. Use **Settings → MCP servers** to register an approved endpoint, explicitly discover its tool list, inspect the schema and hash, or disable it. This alpha supports stateless JSON discovery for MCP 2025-11-25. Endpoint credentials, server-sent events, and model tool invocation are tracked in [public readiness](PUBLIC_READINESS.md).

## Data and upgrades

Use `make server-report` for the exact deployed source revision, image identity, and schema. Before upgrades, make a protected backup with `make server-backup` and validate a restoration to a separate empty installation. See `make help` for `server-validate-backup`, `server-restore`, and `server-upgrade` and for the required confirmation flags. Backup media carries workspace data and must receive the same access controls as the live installation. Private keys and credentials have their own recovery procedure.
