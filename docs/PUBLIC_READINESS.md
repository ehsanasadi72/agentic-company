# Public readiness

The initial alpha evaluates installing the software, setting up a fresh workspace, and keeping human and agent work visible. Wider network use requires separate acceptance on the selected installation. The benchmark below informs the development backlog.

## Identity and workspace administration

**Current:** OIDC sessions, self-service inventory and revocation for browser sessions, workspace roles, UI to list, grant, change and revoke roles by subject, and paginated security audit events in Settings. The role API and the browser use the same authorization registry.

**Next:** invite lifecycle, identity directory, a policy for administrator-led session revocation, and an explicit decision on local accounts alongside OIDC. Verify viewer, editor, reviewer, administrator, revoked user and cross-workspace denial in the UI with two isolated workspaces. n8n's project and role boundaries are a useful benchmark for how to present membership and scoped access. [n8n role and access docs](https://docs.n8n.io/user-management/rbac/)

## MCP and extension management

**Current:** the built-in tool registry has typed schemas, versioned grants, scoped execution and receipts. Workspace admins can register operator-approved MCP endpoints, enable or disable discovery, and save a versioned tool catalog from a compatible stateless JSON server. The catalog has a content hash. Tool invocation is planned. [MCP catalog guide](MCP_CATALOG.md)

**Next:** add write-only credentials, session support and compatibility tests with an independent MCP server. Pin a reviewed schema version to an Agent or Project grant with timeout, call count and revocation. First support operator-approved HTTPS Streamable HTTP discovery and one read tool in an isolated server. Pin the destination across DNS resolution, validate and bound requests and results, handle auth and expiry, and record invocation evidence without secrets. Add explicit review and reconciliation before supporting write effects. Dify's remote MCP server and tool refresh flow set the usability baseline. [Dify tool management](https://github.com/langgenius/dify-docs/blob/main/en/self-host/use-dify/workspace/tools.mdx) · [MCP transport contract](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

## Metrics, logs and audit

**Current:** workspace admins can see active model queue counts, age of the oldest item, recent state counts and diagnostic reasons. Model runs have cost and state records. In OIDC mode, workspace admins can filter and page through recorded security events by action, and download the latest 500 matching records in an audited export.

**Next:** emit structured correlated logs and OpenTelemetry spans across API, queue, model and tool, with prompt and result bodies opt-in. Expose internal Prometheus metrics for request rate, error rate, latency, queue age, stalled leases and resource use. Keep tenant and Run IDs out of metric labels. Use explicit health objectives and test an alert and recovery. Define audit retention and a separate protected sink. Use n8n's internal scrape pattern for service metrics and Langfuse's per-call trace and cost evidence for agent runs. [n8n Prometheus setup](https://github.com/n8n-io/n8n-docs/blob/main/docs/deploy/host-n8n/configure-n8n/basic-configuration/configuration-examples/enable-prometheus-metrics.md) · [Langfuse usage and cost tracking](https://langfuse.com/docs/observability/features/token-and-cost-tracking)

## Security and lifecycle

Verify credential rotation, real OIDC session revocation, tenant isolation, egress denial, backup and restore, dependency and image scanning, artifact provenance, quotas, and operational alerts on the supported deployment. Define access and lifecycle policies before handling real tenants. Publish a tested release and rollback guide for each supported schema and image version.

## Model compatibility

Workspace admins can configure image support and a provider-reported model ID on each model profile. These settings are versioned and revalidated before dispatch. Verify a candidate provider with synthetic images and responses before enabling compatibility on a real workspace.

## UX acceptance

Start a clean Local instance without an API key. Create a workspace or open the sample, find one work item, open its evidence, and return to the queue. Use the same flow on a narrow screen and with a keyboard. In OIDC mode, open administration with an admin and check that a viewer cannot read or change protected records.
